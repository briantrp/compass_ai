import { defineStore } from "pinia"
import { ref } from "vue"
import { deleteConversation, getMessages, listConversations } from "@/api/chat"
import { __ } from "@/i18n/translate"
import type { ConversationItem, MessageItem } from "@/types/chat"
import type { LoadState } from "@/types/state"

export const LIST_PAGE = 20
export const MESSAGE_PAGE = 50
const TITLE_MAX_CHARS = 60

/** Same cut as the server, which counts code points and not UTF-16 units. */
export const titleOf = (question: string): string => [...question].slice(0, TITLE_MAX_CHARS).join("")

export const useChatStore = defineStore("compass-chat", () => {
	const conversations = ref<ConversationItem[]>([])
	const listState = ref<LoadState>({ status: "idle" })
	const hasMore = ref(false)
	const activeId = ref<string | null>(null)
	const messages = ref<MessageItem[]>([])
	const messageState = ref<LoadState>({ status: "idle" })
	// The server stores no thinking text, so it is kept per message for this session: it stays, collapsed.
	const reasoning = ref<Record<string, string>>({})
	function keepReasoning(message: string, text: string): void {
		if (text) reasoning.value[message] = text
	}
	// guards against a slow answer for a conversation the user already left
	let messageToken = 0
	// new conversations whose title waits for the stored question
	const untitled = new Set<string>()

	function titleFromStored(id: string): void {
		const question = untitled.has(id) ? messages.value.find((m) => m.role === "user") : undefined
		if (!question) return
		untitled.delete(id)
		const title = titleOf(question.content)
		conversations.value = conversations.value.map((c) => (c.name === id ? { ...c, title } : c))
	}

	async function loadFirstPage(): Promise<void> {
		listState.value = { status: "loading" }
		const result = await listConversations(0, LIST_PAGE)
		if (!result.ok) {
			listState.value = { status: "error", error: result.error }
			return
		}
		conversations.value = result.data.items
		hasMore.value = result.data.has_more
		listState.value = { status: "ready" }
	}

	async function loadMore(): Promise<void> {
		if (!hasMore.value || listState.value.status === "loading") return
		const result = await listConversations(conversations.value.length, LIST_PAGE)
		if (!result.ok) {
			listState.value = { status: "error", error: result.error }
			return
		}
		const known = new Set(conversations.value.map((c) => c.name))
		conversations.value = [...conversations.value, ...result.data.items.filter((c) => !known.has(c.name))]
		hasMore.value = result.data.has_more
	}

	/** API-04 returns newest first; the UI reverses (DD section 6). */
	async function refreshMessages(): Promise<void> {
		const id = activeId.value
		const token = ++messageToken
		if (!id) {
			messages.value = []
			messageState.value = { status: "idle" }
			return
		}
		if (messages.value.length === 0) messageState.value = { status: "loading" }
		const result = await getMessages(id, 0, MESSAGE_PAGE)
		if (token !== messageToken) return
		if (!result.ok) {
			messageState.value = { status: "error", error: result.error }
			return
		}
		messages.value = [...result.data.items].reverse()
		messageState.value = { status: "ready" }
		titleFromStored(id)
	}

	function select(id: string | null): void {
		if (id === activeId.value) return
		activeId.value = id
		messages.value = []
		void refreshMessages()
	}

	/**
	 * Called after the first send created a conversation: keep the messages, add the row.
	 * Without a title the row gets a neutral one until the stored question is loaded.
	 */
	function adopt(id: string, title: string | null): void {
		activeId.value = id
		if (title === null) untitled.add(id)
		if (!conversations.value.some((c) => c.name === id)) {
			conversations.value = [
				{
					name: id,
					title: title ?? __("New conversation"),
					last_message_at: new Date().toISOString(),
					context_doctype: null,
					context_name: null,
					context_accessible: true,
				},
				...conversations.value,
			]
		}
	}

	async function remove(id: string): Promise<boolean> {
		const result = await deleteConversation(id)
		if (!result.ok) return false
		const index = conversations.value.findIndex((c) => c.name === id)
		conversations.value = conversations.value.filter((c) => c.name !== id)
		if (activeId.value === id) {
			const next = conversations.value[index] ?? conversations.value[index - 1] ?? null
			activeId.value = null
			messages.value = []
			select(next ? next.name : null)
		}
		return true
	}

	return {
		reasoning,
		keepReasoning,
		conversations, listState, hasMore, activeId, messages, messageState,
		loadFirstPage, loadMore, select, adopt, remove, refreshMessages,
	}
})
