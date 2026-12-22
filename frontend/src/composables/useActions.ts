import { onScopeDispose, ref, watch, type Ref } from "vue"
import { listActions } from "@/api/actions"
import type { RealtimeConnection } from "@/api/realtime"
import { parseStreamEvent, type StreamState } from "@/api/stream"
import type { ActionItem } from "@/types/actions"

export interface ActionsOptions {
	realtime: RealtimeConnection
	conversation: Ref<string | null>
	stream: Readonly<Ref<StreamState>>
}

/** The proposals of the open conversation. The stored list is the truth, the event only shows one sooner. */
export function useActions(options: ActionsOptions) {
	const actions = ref<ActionItem[]>([])
	const failed = ref(false)
	let token = 0

	async function load(): Promise<void> {
		const conversation = options.conversation.value
		const mine = ++token
		if (!conversation) {
			actions.value = []
			return
		}
		const result = await listActions({ conversation })
		if (mine !== token) return
		failed.value = !result.ok
		// newest first from the server, the chat reads oldest first
		if (result.ok) actions.value = [...result.data].reverse()
	}

	function upsert(action: ActionItem): void {
		const known = actions.value.some((a) => a.name === action.name)
		actions.value = known
			? actions.value.map((a) => (a.name === action.name ? action : a))
			: [...actions.value, action]
	}

	watch(
		options.conversation,
		() => {
			actions.value = []
			void load()
		},
		{ immediate: true },
	)
	// also covers a browser without a socket: the polled answer ends the stream state
	watch(
		() => options.stream.value.status,
		(status) => {
			if (status === "done" || status === "stopped" || status === "error") void load()
		},
	)
	const offEvent = options.realtime.subscribe("compass_chat", (payload) => {
		const event = parseStreamEvent(payload)
		if (event?.type === "action" && event.conversation === options.conversation.value) upsert(event.action)
	})
	const offReconnect = options.realtime.onReconnect(() => void load())
	onScopeDispose(() => {
		offEvent()
		offReconnect()
	})

	return { actions, failed, load, upsert }
}
