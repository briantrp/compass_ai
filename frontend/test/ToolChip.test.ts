import { mount } from "@vue/test-utils"
import { describe, expect, it } from "vitest"
import ToolChip from "@/chat/components/ToolChip.vue"

describe("ToolChip", () => {
	it.each([
		["running", "Running"],
		["ok", "Completed"],
		["error", "Error"],
	] as const)("%s shows an icon and a text, not colour alone", async (status, text) => {
		const wrapper = mount(ToolChip, { props: { name: "get_doc", summary: "ToDo T1", status } })
		expect(wrapper.find("svg").exists()).toBe(true)
		expect(wrapper.text()).toContain(text)
		expect(wrapper.text()).toContain("Get doc")
		// the raw call (name and argument summary) sits behind the header
		await wrapper.get("button").trigger("click")
		expect(wrapper.text()).toContain("Parameters")
		expect(wrapper.text()).toContain('"tool": "get_doc"')
	})
	it("never carries a result and shows no duration", () => {
		const wrapper = mount(ToolChip, { props: { name: "get_doc", summary: "ToDo T1", status: "ok" } })
		expect(wrapper.text()).not.toMatch(/\d s\b/)
		expect(Object.keys(wrapper.props())).not.toContain("result")
	})
	it("shows Skill loaded for load_skill", () => {
		const wrapper = mount(ToolChip, { props: { name: "load_skill", summary: "invoices", status: "ok" } })
		expect(wrapper.text()).toContain("Skill loaded")
		expect(wrapper.text()).toContain("invoices")
	})
})
