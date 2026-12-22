import { onScopeDispose, readonly, ref, type Ref } from "vue"
import { sendMessage, stopMessage } from "@/api/chat"
import { apiErrorText } from "@/api/errors"
import type { RealtimeConnection } from "@/api/realtime"
import {
	STALL_MS,
	applyEvent,
	createFrameBatcher,
	parseStreamEvent,
	type StreamEvent,
	type StreamState,
} from "@/api/stream"
import { titleOf, useChatStore } from "@/stores/chat"

export interface StreamContext {
	doctype: string
	name: string
}

export interface ChatStreamOptions {
	realtime: RealtimeConnection
	conversation: Ref<string | null>
	/** Called when the first send created a conversation (the page swaps the route). */
	onCreated?: (id: string, firstText: string) => void
	/** Provider picked in the model selector (name), sent with each question. */
	provider?: Ref<string | null>
}

/** The stream may never reach the browser (socket blocked); the stored answer is then polled. */
export const POLL_MS = 2000

const isEnd = (event: StreamEvent) => ["done", "stopped", "error"].includes(event.type)

export function useChatStream(options: ChatStreamOptions) {
	const store = useChatStore()
	const state = ref<StreamState>({ status: "idle" })
	const activeMessage = ref<string | null>(null)
	const stopping = ref(false)
	const resyncing = ref(false)
	const sendError = ref<string | null>(null)
	let internal: StreamState = { status: "idle" }
	let lastSeq = -1
	let lastText = ""
	let lastContext: StreamContext | undefined
	let lastPage: StreamContext | null | undefined
	/** The server's verdict on the page context of the last question (ok, not_permitted, not_found, none). */
	const contextStatus = ref("none")
	let stallTimer: ReturnType<typeof setTimeout> | null = null

	// PERF-08: events update `internal` at once, the reactive state moves once per frame
	const batcher = createFrameBatcher(() => {
		state.value = internal
	})

	function armStall(delay = STALL_MS): void {
		if (stallTimer) clearTimeout(stallTimer)
		stallTimer = setTimeout(async () => {
			await resync(false)
			// still running after the check: keep polling until the stored answer is final
			if (activeMessage.value) armStall(POLL_MS)
		}, delay)
	}

	function clearStall(): void {
		if (stallTimer) clearTimeout(stallTimer)
		stallTimer = null
	}

	function reset(status: StreamState): void {
		internal = status
		lastSeq = -1
		batcher.cancel()
		state.value = status
	}

	async function resync(notify = true): Promise<void> {
		if (!activeMessage.value) return
		resyncing.value = notify
		await store.refreshMessages()
		resyncing.value = false
		const stored = store.messages.find((m) => m.name === activeMessage.value)
		if (stored && stored.status !== "running") {
			clearStall()
			activeMessage.value = null
			stopping.value = false
			batcher.cancel()
			internal =
				stored.status === "error"
					? { status: "error", kind: stored.error_kind ?? "internal", errorId: null }
					: stored.status === "stopped"
						? { status: "stopped" }
						: { status: "done", reason: "done" }
			state.value = internal
		}
	}

	async function finish(): Promise<void> {
		clearStall()
		batcher.cancel()
		state.value = internal
		await store.refreshMessages()
		activeMessage.value = null
		stopping.value = false
	}

	function onEvent(payload: unknown): void {
		const event = parseStreamEvent(payload)
		if (!event || event.conversation !== options.conversation.value) return
		if (activeMessage.value === null) {
			// a second tab started an answer: adopt it, the server guards double sends
			if (event.type !== "start") return
			activeMessage.value = event.message
			void store.refreshMessages()
		}
		if (event.message !== activeMessage.value) return
		const next = applyEvent(internal, event, lastSeq)
		if (next.state === internal && next.lastSeq === lastSeq) return
		internal = next.state
		lastSeq = next.lastSeq
		if (next.state.status === "streaming") store.keepReasoning(event.message, next.state.reasoning)
		if (next.gap) void store.refreshMessages()
		if (isEnd(event)) {
			void finish()
			return
		}
		armStall()
		batcher.push("")
	}

	const offEvent = options.realtime.subscribe("compass_chat", onEvent)
	const offReconnect = options.realtime.onReconnect(() => void resync())
	onScopeDispose(() => {
		offEvent()
		offReconnect()
		clearStall()
		batcher.cancel()
	})

	/** Returns false when the server refused: the text then stays in the input. */
	async function send(
		text: string,
		context?: StreamContext,
		onAccepted?: () => void,
		page?: StreamContext | null,
	): Promise<boolean> {
		sendError.value = null
		const result = await sendMessage({
			conversation: options.conversation.value,
			text,
			contextDoctype: context?.doctype,
			contextName: context?.name,
			pageContext: page,
			provider: options.provider?.value,
		})
		if (!result.ok) {
			sendError.value = apiErrorText(result.error)
			return false
		}
		lastText = text
		lastContext = context
		lastPage = page
		contextStatus.value = result.data.context_status
		onAccepted?.()
		const created = options.conversation.value === null
		activeMessage.value = result.data.assistant_message
		reset({ status: "waiting" })
		if (created) {
			// a redacted question: the raw text must not become the title, the store takes it from the stored one
			store.adopt(result.data.conversation, result.data.redacted?.length ? null : titleOf(text))
			options.onCreated?.(result.data.conversation, text)
		}
		// the first events can arrive before this call returns: the stored state settles it
		await resync(false)
		if (activeMessage.value) armStall(POLL_MS)
		return true
	}

	function resetContextStatus(): void {
		contextStatus.value = "none"
	}

	async function stop(): Promise<void> {
		const message = activeMessage.value
		if (!message || stopping.value) return
		stopping.value = true
		const result = await stopMessage(message)
		if (!result.ok) stopping.value = false
	}

	async function retry(): Promise<void> {
		if (lastText) await send(lastText, lastContext, undefined, lastPage)
	}

	// `readonly()` would make the arrays deeply readonly and break the component props
	const publicState: Readonly<Ref<StreamState>> = state
	return {
		state: publicState,
		activeMessage: readonly(activeMessage),
		stopping: readonly(stopping),
		resyncing: readonly(resyncing),
		sendError: readonly(sendError),
		contextStatus: readonly(contextStatus),
		send,
		resetContextStatus,
		stop,
		retry,
		resync,
	}
}
