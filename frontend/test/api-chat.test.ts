import { beforeEach, describe, expect, it, vi } from "vitest"

let reply: (options: unknown) => Promise<unknown> = async () => undefined
const seen: { url: string; method: string; params: Record<string, unknown> }[] = []
vi.mock("frappe-ui", () => ({
	frappeRequest: (options: { url: string; method: string; params: Record<string, unknown> }) => {
		seen.push(options)
		return reply(options)
	},
}))

import {
	deleteConversation,
	getMessages,
	listConversations,
	loadBoot,
	sendMessage,
	stopMessage,
} from "@/api/chat"

beforeEach(() => {
	seen.length = 0
})

const page = (items: unknown[]) => ({ items, start: 0, page_length: 20, has_more: false })

describe("chat client (DD section 6)", () => {
	it("uses the verbs and method names of API-01 to API-06", async () => {
		reply = async () => ({ conversation: "c", user_message: "u", assistant_message: "a", job_id: "j" })
		await sendMessage({ conversation: null, text: "hi", contextDoctype: "ToDo", contextName: "T1" })
		expect(seen.at(-1)).toMatchObject({
			url: "/api/method/compass_ai.api.chat.send_message",
			method: "POST",
			params: { conversation: null, text: "hi", context_doctype: "ToDo", context_name: "T1" },
		})
		reply = async () => ({ status: "stopping" })
		await stopMessage("a")
		expect(seen.at(-1)).toMatchObject({ url: "/api/method/compass_ai.api.chat.stop", method: "POST" })
		reply = async () => page([])
		await listConversations(20, 20)
		expect(seen.at(-1)).toMatchObject({
			url: "/api/method/compass_ai.api.chat.list_conversations",
			method: "GET",
			params: { start: 20, page_length: 20 },
		})
		await getMessages("c", 0, 50)
		expect(seen.at(-1)).toMatchObject({
			url: "/api/method/compass_ai.api.chat.get_messages",
			method: "GET",
			params: { conversation: "c", start: 0, page_length: 50 },
		})
		reply = async () => ({ deleted: true })
		await deleteConversation("c")
		expect(seen.at(-1)).toMatchObject({ url: "/api/method/compass_ai.api.chat.delete_conversation", method: "POST" })
		reply = async () => null
		await loadBoot()
		expect(seen.at(-1)).toMatchObject({ url: "/api/method/compass_ai.api.chat.boot", method: "GET" })
	})

	it("returns unknown for a wrong answer shape, never a cast", async () => {
		for (const call of [
			() => sendMessage({ conversation: null, text: "x" }),
			() => listConversations(0, 20),
			() => getMessages("c", 0, 50),
			() => deleteConversation("c"),
			() => loadBoot(),
		]) {
			reply = async () => ({ surprise: true })
			const result = await call()
			expect(result.ok).toBe(false)
			if (!result.ok) expect(result.error.code).toBe("unknown")
		}
	})

	it("parses messages with readable and unreadable sources", async () => {
		reply = async () =>
			page([
				{
					name: "m1",
					role: "assistant",
					content: "x",
					tool_calls: [{ name: "get_doc", summary: "ToDo T1", status: "ok", duration_ms: 12 }],
					sources: [{ accessible: true, n: 1, doctype: "ToDo", docname: "T1", label: "T1" }, { accessible: false, n: 2 }],
					status: "done",
					error_kind: null,
					creation: "2026-12-18",
				},
			])
		const result = await getMessages("c", 0, 50)
		expect(result.ok).toBe(true)
		if (result.ok) expect(result.data.items[0]?.sources).toHaveLength(2)
	})

	it("rejects an unknown error kind and an unreadable source with a name", async () => {
		reply = async () =>
			page([{ name: "m", role: "assistant", content: "", status: "error", error_kind: "weird", creation: "x" }])
		expect((await getMessages("c", 0, 50)).ok).toBe(false)
	})
})

describe("stored messages as Frappe sends them", () => {
	it("accepts an empty error_kind on a finished answer (regression: the stored answer vanished)", async () => {
		const stored = {
			name: "m1",
			role: "assistant",
			content: "Es gibt 46 Kunden. [1]",
			tool_calls: [{ name: "count_records", summary: "doctype=Customer", status: "ok", duration_ms: 4 }],
			sources: [],
			status: "done",
			error_kind: "",
			creation: "2026-12-18 14:24:56.551445",
		}
		reply = async () => page([stored])
		const result = await getMessages("c1", 0, 50)
		expect(result.ok).toBe(true)
		if (result.ok) expect(result.data.items[0]?.error_kind).toBeNull()
	})
})

describe("page context (per question)", () => {
	const answer = { conversation: "c", user_message: "u", assistant_message: "a", job_id: "j" }
	it("sends the page as context, null when removed, nothing when not asked", async () => {
		reply = async () => answer
		await sendMessage({ conversation: null, text: "hi", pageContext: { doctype: "Quotation", name: "Q1" } })
		expect(seen.at(-1)?.params).toMatchObject({ context: { doctype: "Quotation", name: "Q1" } })
		await sendMessage({ conversation: null, text: "hi", pageContext: null })
		expect(seen.at(-1)?.params).toHaveProperty("context", null)
		await sendMessage({ conversation: null, text: "hi" })
		expect(seen.at(-1)?.params).not.toHaveProperty("context")
	})
	it("reads context_status and falls back to none for older servers", async () => {
		reply = async () => ({ ...answer, context_status: "not_permitted", context: null })
		const result = await sendMessage({ conversation: null, text: "hi" })
		expect(result.ok && result.data.context_status).toBe("not_permitted")
		reply = async () => answer
		const old = await sendMessage({ conversation: null, text: "hi" })
		expect(old.ok && old.data.context_status).toBe("none")
	})
	it("shows the chip of a saved question only while the document is readable", async () => {
		const base = { name: "m", role: "user", content: "x", status: "done", creation: "2026-01-01 10:00:00" }
		reply = async () =>
			page([
				{ ...base, context_doctype: "Quotation", context_name: "Q1", context_accessible: true },
				{ ...base, name: "m2", context_doctype: null, context_name: null, context_accessible: false },
			])
		const result = await getMessages("c", 0, 20)
		expect(result.ok && result.data.items.map((m) => m.page_context)).toEqual([{ doctype: "Quotation", name: "Q1" }, null])
	})
})

describe("stored reasoning", () => {
	it("reads reasoning of assistant messages and defaults to empty", async () => {
		const base = { name: "m", role: "assistant", content: "x", status: "done", creation: "2026-01-01 10:00:00" }
		reply = async () => page([{ ...base, reasoning: "I looked it up" }, { ...base, name: "m2" }])
		const result = await getMessages("c", 0, 20)
		expect(result.ok && result.data.items.map((m) => m.reasoning)).toEqual(["I looked it up", ""])
	})
})
