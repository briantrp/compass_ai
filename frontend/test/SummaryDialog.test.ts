import { flushPromises, mount } from "@vue/test-utils"
import { describe, expect, it } from "vitest"
import SummaryDialog from "@/chat/views/SummaryDialog.vue"
import type { SummaryView } from "@/chat/summary"

// Reka's dialog portals to the body, so the text is read from the document.
async function show(view: SummaryView) {
	const wrapper = mount(SummaryDialog, { props: { doctype: "Quotation", name: "Q1", view, open: true }, attachTo: document.body })
	await flushPromises()
	return wrapper
}

describe("SummaryDialog", () => {
	it("shimmers until the first delta, then shows the streamed markdown with a cursor", async () => {
		const wrapper = await show({ phase: "waiting", text: "", errorKind: "" })
		expect(document.body.textContent).toContain("Summarising in the background")
		await wrapper.setProps({ view: { phase: "streaming", text: "**Offer** ok", errorKind: "" } })
		await flushPromises()
		expect(document.body.textContent).not.toContain("Summarising in the background")
		expect(document.body.querySelector(".cp-cursor")).not.toBeNull()
		await wrapper.setProps({ view: { phase: "done", text: "**Offer** ok", errorKind: "" } })
		expect(document.body.querySelector(".cp-cursor")).toBeNull()
		expect(document.body.textContent).not.toContain("Created by AI")
		wrapper.unmount()
	})
	it("shows the error text", async () => {
		const wrapper = await show({ phase: "error", text: "", errorKind: "too_long" })
		expect(document.body.textContent).toContain("The document is too long to summarise.")
		wrapper.unmount()
	})
})

describe("SummaryDialog next steps", () => {
	it("offers the next-steps button under a finished summary and asks for them", async () => {
		const wrapper = await show({ mode: "summary", phase: "done", text: "Short briefing.", errorKind: "" })
		const button = [...document.body.querySelectorAll("button")].find((b) => b.textContent?.includes("Suggest next steps"))
		expect(button).toBeTruthy()
		button!.click()
		expect(wrapper.emitted("nextSteps")).toHaveLength(1)
		wrapper.unmount()
	})
	it("shows the title Next steps and the streamed list, no tool rows, no button", async () => {
		const wrapper = await show({
			mode: "next_steps",
			phase: "streaming",
			text: "1. Call the customer",
			errorKind: "",
			steps: [{ tool: "search_records", status: "ok" }],
		})
		expect(document.body.textContent).toContain("Next steps")
		expect(document.body.textContent).toContain("Call the customer")
		expect(document.body.textContent).not.toContain("Search records")
		expect(document.body.textContent).not.toMatch(/\d steps?\b/)
		expect(document.body.textContent).not.toContain("Suggest next steps")
		wrapper.unmount()
	})
})
