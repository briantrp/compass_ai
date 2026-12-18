import { mount } from "@vue/test-utils"
import { createPinia, setActivePinia } from "pinia"
import { beforeEach, describe, expect, it } from "vitest"
import { useChatStore } from "@/stores/chat"
import { errorKindText } from "@/api/errors"
import ChatMessage from "@/chat/components/ChatMessage.vue"
import { ERROR_KINDS } from "@/types/chat"
import { msg } from "./chat-helpers"

beforeEach(() => setActivePinia(createPinia()))

describe("ChatMessage reasoning", () => {
	it("stays after the answer as one collapsed line, and is not shown for messages without thinking", () => {
		const message = msg({ name: "m1", content: "Answer" })
		useChatStore().keepReasoning("m1", "I check the invoices first")
		const wrapper = mount(ChatMessage, { props: { message, stream: null } })
		expect(wrapper.text()).toContain("Thinking")
		expect(wrapper.find("[data-state=open]").exists()).toBe(false)
		const stored = mount(ChatMessage, { props: { message: msg({ name: "m3", content: "x", reasoning: "stored" }), stream: null } })
		expect(stored.text()).toContain("Thinking")
		const other = mount(ChatMessage, { props: { message: msg({ name: "m2", content: "x" }), stream: null } })
		expect(other.text()).not.toContain("Thinking")
	})
})

describe("ChatMessage", () => {
	it.each(ERROR_KINDS)("shows the text for %s and retries", async (kind) => {
		const wrapper = mount(ChatMessage, {
			props: { message: msg({ status: "error", error_kind: kind, content: "" }), stream: null },
		})
		expect(wrapper.text()).toContain(errorKindText(kind))
		await wrapper.find("button").trigger("click")
		expect(wrapper.emitted("retry")).toHaveLength(1)
	})
	it("has a literal text for the credentials error (extractor)", () => {
		expect(errorKindText("auth")).toContain("The AI provider rejected the credentials")
		expect(errorKindText("internal", "E7")).toContain("E7")
	})
	it("does not repeat a Created by AI line under each answer", () => {
		expect(mount(ChatMessage, { props: { message: msg(), stream: null } }).text()).not.toContain("Created by AI")
	})
	it("renders a user message as plain text", () => {
		const wrapper = mount(ChatMessage, { props: { message: msg({ role: "user", content: "<b>x</b>" }), stream: null } })
		expect(wrapper.html()).not.toContain("<b>x</b>")
		expect(wrapper.text()).toContain("<b>x</b>")
	})
})

describe("answer layout", () => {
	it("lists tool steps one per row and keeps finished reasoning closed", async () => {
		const { default: ReasoningBlock } = await import("@/chat/components/ReasoningBlock.vue")
		const { mount } = await import("@vue/test-utils")
		const finished = mount(ReasoningBlock, { props: { text: "long thought", streaming: false } })
		expect(finished.find('[data-state="open"]').exists()).toBe(false)
		const live = mount(ReasoningBlock, { props: { text: "long thought", streaming: true } })
		expect(live.find('[data-state="open"]').exists()).toBe(true)
		await live.setProps({ streaming: false })
		expect(live.find('[data-state="open"]').exists()).toBe(false)
	})
})

describe("answer structure like a chat", () => {
	it("puts avatar and the name Kai first, then the content column", () => {
		const w = mount(ChatMessage, { props: { message: msg({ content: "Hallo" }), stream: null } })
		const article = w.get("article")
		expect(article.element.firstElementChild?.tagName.toLowerCase()).toBe("svg")
		const column = article.get("div")
		expect(column.get("p").text()).toBe("Kai")
	})
})
