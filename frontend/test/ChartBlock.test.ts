import { flushPromises, mount } from "@vue/test-utils"
import { beforeEach, describe, expect, it, vi } from "vitest"
import ChartBlock from "@/components/charts/ChartBlock.vue"
import { splitCharts } from "@/utils/chartBlock"

const made = vi.hoisted(() => [] as { options: Record<string, unknown> }[])
vi.mock("frappe-charts", () => ({
	Chart: class {
		constructor(_host: Element, options: Record<string, unknown>) {
			made.push({ options })
		}
	},
}))

const spec = { type: "bar", title: "Open invoices", labels: ["ACME", "Globex"], datasets: [{ name: "CHF", values: [1200, 300.5] }] }
const block = (value: unknown) => "```chart\n" + (typeof value === "string" ? value : JSON.stringify(value)) + "\n```"

beforeEach(() => {
	made.length = 0
})

describe("splitCharts", () => {
	it("cuts a chart block out of the text around it", () => {
		const parts = splitCharts(`Before\n\n${block(spec)}\n\nAfter`)
		expect(parts.map((p) => p.kind)).toEqual(["text", "chart", "text"])
		expect(parts[1]).toMatchObject({ kind: "chart", chart: { type: "bar", labels: ["ACME", "Globex"] } })
	})

	it("leaves text without a chart as one part", () => {
		expect(splitCharts("Just text\n```js\n1\n```")).toEqual([{ kind: "text", text: "Just text\n```js\n1\n```" }])
	})

	it("waits for a block that is still streaming", () => {
		expect(splitCharts('Intro\n```chart\n{"type":"bar"').map((p) => p.kind)).toEqual(["text", "pending"])
	})

	it.each([
		["not JSON", "nope"],
		["unknown type", { ...spec, type: "radar" }],
		["no labels", { ...spec, labels: [] }],
		["values that do not match the labels", { ...spec, datasets: [{ name: "x", values: [1] }] }],
		["a value that is no number", { ...spec, datasets: [{ name: "x", values: [1, "2"] }] }],
		["too many labels", { ...spec, labels: Array(51).fill("a"), datasets: [{ name: "x", values: Array(51).fill(1) }] }],
	])("shows %s as the text it is", (_name, bad) => {
		expect(splitCharts(block(bad)).map((p) => p.kind)).toEqual(["text"])
	})

	it("takes markup out of every string", () => {
		const bad = { ...spec, title: "<img src=x>", labels: ["<b>a</b>", "b"], datasets: [{ name: "<i>", values: [1, 2] }] }
		const [part] = splitCharts(block(bad))
		expect(JSON.stringify(part)).not.toMatch(/[<>]/)
	})
})

describe("ChartBlock", () => {
	it("draws the chart and offers the same numbers as a table for screen readers", async () => {
		const [part] = splitCharts(block(spec))
		if (part?.kind !== "chart") throw new Error("no chart")
		const w = mount(ChartBlock, { props: { chart: part.chart } })
		await flushPromises()
		expect(made).toHaveLength(1)
		expect(made[0]!.options).toMatchObject({ type: "bar", data: { labels: ["ACME", "Globex"] } })
		expect(w.text()).toContain("Open invoices")
		expect(w.get("table").text()).toContain("1200")
	})
})
