import { describe, expect, it } from "vitest"
import { extractPlan } from "@/chat/plan"

describe("extractPlan", () => {
	it("turns a task list into plan items and keeps the rest of the text", () => {
		const plan = extractPlan("Here is the plan:\n\n- [x] Find invoices\n- [ ] Check totals\n- [ ] Write summary\n\nTell me when to go on.")
		expect(plan?.items).toEqual([
			{ done: true, label: "Find invoices" },
			{ done: false, label: "Check totals" },
			{ done: false, label: "Write summary" },
		])
		expect(plan?.text).toBe("Here is the plan:\n\nTell me when to go on.")
	})
	it("ignores normal lists and a single task", () => {
		expect(extractPlan("- one\n- two")).toBeNull()
		expect(extractPlan("- [ ] only one")).toBeNull()
		expect(extractPlan("no list")).toBeNull()
	})
})
