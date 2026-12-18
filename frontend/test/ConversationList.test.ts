import { flushPromises, mount } from "@vue/test-utils"
import { afterEach, describe, expect, it } from "vitest"
import ConversationList from "@/chat/components/ConversationList.vue"
import type { ConversationItem } from "@/types/chat"

const item = (n: number): ConversationItem => ({
	name: `c${n}`,
	title: `Chat ${n}`,
	last_message_at: "2026-12-18",
	context_doctype: null,
	context_name: null,
	context_accessible: true,
})
const base = { items: [], activeId: null, hasMore: false }
afterEach(() => (document.body.innerHTML = ""))

describe("ConversationList", () => {
	it("shows six skeleton rows while loading", () => {
		const wrapper = mount(ConversationList, { props: { ...base, state: { status: "loading" } } })
		expect(wrapper.findAll('[data-testid="skeleton-row"]')).toHaveLength(6)
	})
	it("shows the empty text and the error with Try again", async () => {
		const empty = mount(ConversationList, { props: { ...base, state: { status: "ready" } } })
		expect(empty.text()).toContain("No conversations yet.")
		const failed = mount(ConversationList, {
			props: { ...base, state: { status: "error", error: { code: "network", message: "", status: 0 } } },
		})
		await failed.findAll("button").find((b) => b.text() === "Try again")?.trigger("click")
		expect(failed.emitted("retry")).toHaveLength(1)
	})
	it("offers Load more for a full page", async () => {
		const items = Array.from({ length: 20 }, (_, i) => item(i))
		const wrapper = mount(ConversationList, { props: { items, activeId: "c1", hasMore: true, state: { status: "ready" } } })
		expect(wrapper.findAll("li")).toHaveLength(21)
		await wrapper.findAll("button").find((b) => b.text() === "Load more")?.trigger("click")
		expect(wrapper.emitted("loadMore")).toHaveLength(1)
	})
	it("deletes only after the dialog is confirmed", async () => {
		const wrapper = mount(ConversationList, {
			props: { items: [item(1)], activeId: null, hasMore: false, state: { status: "ready" } },
			attachTo: document.body,
		})
		await wrapper.find('button[aria-label="Delete conversation"]').trigger("click")
		await flushPromises()
		expect(wrapper.emitted("remove")).toBeUndefined()
		const confirm = [...document.body.querySelectorAll("button")].find((b) => b.textContent?.trim() === "Delete")
		confirm?.click()
		await flushPromises()
		expect(wrapper.emitted("remove")).toEqual([["c1"]])
		wrapper.unmount()
	})
})
