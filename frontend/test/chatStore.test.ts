import { createPinia, setActivePinia } from "pinia"
import { beforeEach, describe, expect, it, vi } from "vitest"
import type { ConversationItem } from "@/types/chat"
import { msg } from "./chat-helpers"

const apiMock = vi.hoisted(() => ({
	listConversations: vi.fn(),
	getMessages: vi.fn(),
	deleteConversation: vi.fn(),
}))
vi.mock("@/api/chat", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/api/chat")>()), ...apiMock }))

import { useChatStore } from "@/stores/chat"

const conv = (n: number): ConversationItem => ({
	name: `c${n}`,
	title: `T${n}`,
	last_message_at: "x",
	context_doctype: null,
	context_name: null,
	context_accessible: true,
})
const page = (items: ConversationItem[], has_more = false) => ({ ok: true, data: { items, start: 0, page_length: 20, has_more } })

beforeEach(() => {
	setActivePinia(createPinia())
	vi.clearAllMocks()
	apiMock.getMessages.mockResolvedValue({ ok: true, data: { items: [msg({ name: "new" }), msg({ name: "old" })], start: 0, page_length: 50, has_more: false } })
})

describe("chat store", () => {
	it("loads 20 per page and appends without duplicates", async () => {
		const store = useChatStore()
		apiMock.listConversations.mockResolvedValueOnce(page([conv(1), conv(2)], true))
		await store.loadFirstPage()
		expect(apiMock.listConversations).toHaveBeenCalledWith(0, 20)
		expect(store.hasMore).toBe(true)
		apiMock.listConversations.mockResolvedValueOnce(page([conv(2), conv(3)]))
		await store.loadMore()
		expect(apiMock.listConversations).toHaveBeenLastCalledWith(2, 20)
		expect(store.conversations.map((c) => c.name)).toEqual(["c1", "c2", "c3"])
		expect(store.hasMore).toBe(false)
	})
	it("reverses API-04 so the oldest message comes first", async () => {
		const store = useChatStore()
		store.select("c1")
		await vi.waitFor(() => expect(store.messages.map((m) => m.name)).toEqual(["old", "new"]))
	})
	it("deleting the active conversation resets the selection to the next one", async () => {
		const store = useChatStore()
		apiMock.listConversations.mockResolvedValueOnce(page([conv(1), conv(2)]))
		await store.loadFirstPage()
		store.select("c1")
		apiMock.deleteConversation.mockResolvedValue({ ok: true, data: { deleted: true } })
		expect(await store.remove("c1")).toBe(true)
		expect(store.activeId).toBe("c2")
		expect(store.conversations.map((c) => c.name)).toEqual(["c2"])
		await store.remove("c2")
		expect(store.activeId).toBeNull()
		expect(store.messages).toEqual([])
	})
	it("keeps the row when the server refuses the delete", async () => {
		const store = useChatStore()
		apiMock.listConversations.mockResolvedValueOnce(page([conv(1)]))
		await store.loadFirstPage()
		apiMock.deleteConversation.mockResolvedValue({ ok: false, error: { code: "permission", message: "", status: 403 } })
		expect(await store.remove("c1")).toBe(false)
		expect(store.conversations).toHaveLength(1)
	})
})
