import { mount } from "@vue/test-utils"
import { describe, expect, it } from "vitest"
import SourceList from "@/chat/components/SourceList.vue"
import type { SourceItem } from "@/types/chat"

// Same conversation, two users: the server decides `accessible` (PERM-06).
const forA: SourceItem[] = [{ accessible: true, n: 1, doctype: "Customer", docname: "CUST-1", label: "Muster AG" }]
const forB: SourceItem[] = [{ accessible: false, n: 1 }]

describe("SourceList", () => {
	it("is closed at first and shows title and link for user A when opened", async () => {
		const wrapper = mount(SourceList, { props: { sources: forA } })
		expect(wrapper.text()).not.toContain("Muster AG")
		await wrapper.get("button").trigger("click")
		expect(wrapper.text()).toContain("Muster AG")
		expect(wrapper.find("a").attributes("href")).toBe("/desk/customer/CUST-1")
	})
	it("shows neither name nor title nor link for user B", async () => {
		const wrapper = mount(SourceList, { props: { sources: forB } })
		await wrapper.get("button").trigger("click")
		expect(wrapper.text()).toContain("Source no longer available")
		expect(wrapper.text()).not.toContain("Muster")
		expect(wrapper.text()).not.toContain("CUST-1")
		expect(wrapper.find("a").exists()).toBe(false)
		expect(wrapper.html()).not.toContain("href")
	})
})
