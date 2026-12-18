import { mount } from "@vue/test-utils"
import { createPinia, setActivePinia } from "pinia"
import { beforeEach, describe, expect, it } from "vitest"
import ChatMessage from "@/chat/components/ChatMessage.vue"
import DataFlowNote from "@/chat/components/DataFlowNote.vue"
import { msg } from "./chat-helpers"

beforeEach(() => setActivePinia(createPinia()))

describe("DataFlowNote", () => {
	it("is one line with the mistakes hint and the provider name, no host and no data kinds", () => {
		const wrapper = mount(DataFlowNote, { props: { provider: { label: "Infomaniak", model: "m", host: "api.acme.test" } } })
		expect(wrapper.findAll("p")).toHaveLength(1)
		expect(wrapper.text()).toBe("AI can make mistakes. Verify results. Data goes to Infomaniak.")
	})
	it("keeps the mistakes hint without a provider", () => {
		expect(mount(DataFlowNote, { props: { provider: null } }).text()).toBe("AI can make mistakes. Verify results.")
	})
	it("answers carry no extra AI label, the line under the input says it", () => {
		expect(mount(ChatMessage, { props: { message: msg(), stream: null } }).text()).not.toContain("Created by AI")
	})
})
