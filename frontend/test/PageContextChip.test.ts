import { mount } from "@vue/test-utils"
import { describe, expect, it } from "vitest"
import PageContextChip from "@/chat/components/PageContextChip.vue"

const context = { doctype: "Quotation", name: "SAL-QTN-2026-00001" }

describe("PageContextChip", () => {
	it("names the document and can be removed", async () => {
		const wrapper = mount(PageContextChip, { props: { context, hint: null } })
		expect(wrapper.text()).toContain("Quotation SAL-QTN-2026-00001")
		await wrapper.get("button").trigger("click")
		expect(wrapper.emitted("remove")).toHaveLength(1)
	})
	it("has no remove button on a saved question and shows a hint", () => {
		const wrapper = mount(PageContextChip, { props: { context, hint: "Kai may not read this document.", removable: false } })
		expect(wrapper.find("button").exists()).toBe(false)
		expect(wrapper.get('[role="status"]').text()).toContain("may not read")
	})
})
