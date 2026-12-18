import { mount } from "@vue/test-utils"
import { describe, expect, it } from "vitest"
import ContextBar from "@/chat/components/ContextBar.vue"

describe("ContextBar", () => {
	it("shows the chip with the title from the API", () => {
		const wrapper = mount(ContextBar, { props: { context: { doctype: "ToDo", name: "T1", title: "Call Muster" }, unavailable: false } })
		expect(wrapper.text()).toContain("Call Muster")
	})
	it("shows the hint, no chip, when the document is not readable", () => {
		const wrapper = mount(ContextBar, { props: { context: null, unavailable: true } })
		expect(wrapper.text()).toContain("This document is no longer available as context.")
	})
	it("renders nothing without context", () => {
		expect(mount(ContextBar, { props: { context: null, unavailable: false } }).text()).toBe("")
	})
})
