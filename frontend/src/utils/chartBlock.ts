/** A chart Kai wrote into an answer as a fenced `chart` block. Model output: checked, never trusted. */
export interface ChartSpec {
	type: "bar" | "line" | "pie" | "percentage"
	title: string
	labels: string[]
	datasets: { name: string; values: number[] }[]
}

export type Segment = { kind: "text"; text: string } | { kind: "chart"; chart: ChartSpec } | { kind: "pending" }

const TYPES = new Set(["bar", "line", "pie", "percentage"])
const MAX_LABELS = 50
const MAX_DATASETS = 5
const MAX_TEXT = 80
const OPEN = /^```chart[ \t]*$/m
const BLOCK = /^```chart[ \t]*\n([\s\S]*?)\n```[ \t]*$/gm

// frappe-charts puts names and labels into its tooltip as HTML: no angle brackets may get there
const clean = (value: unknown): string =>
	(typeof value === "string" || typeof value === "number" ? String(value) : "").replace(/[<>]/g, " ").slice(0, MAX_TEXT)

const isObj = (value: unknown): value is Record<string, unknown> => typeof value === "object" && value !== null

export function parseChart(source: string): ChartSpec | null {
	let raw: unknown
	try {
		raw = JSON.parse(source)
	} catch {
		return null
	}
	if (!isObj(raw) || !TYPES.has(raw.type as string)) return null
	const { labels, datasets } = raw
	if (!Array.isArray(labels) || labels.length === 0 || labels.length > MAX_LABELS) return null
	if (!Array.isArray(datasets) || datasets.length === 0 || datasets.length > MAX_DATASETS) return null
	const sets: ChartSpec["datasets"] = []
	for (const entry of datasets) {
		if (!isObj(entry) || !Array.isArray(entry.values) || entry.values.length !== labels.length) return null
		if (!entry.values.every((v) => typeof v === "number" && Number.isFinite(v))) return null
		sets.push({ name: clean(entry.name), values: entry.values as number[] })
	}
	return { type: raw.type as ChartSpec["type"], title: clean(raw.title), labels: labels.map(clean), datasets: sets }
}

export function splitCharts(text: string): Segment[] {
	const out: Segment[] = []
	let rest = 0
	const push = (part: string) => {
		if (part.trim()) out.push({ kind: "text", text: part })
	}
	for (const match of text.matchAll(BLOCK)) {
		const chart = parseChart(match[1] ?? "")
		if (!chart) continue
		push(text.slice(rest, match.index))
		out.push({ kind: "chart", chart })
		rest = match.index + match[0].length
	}
	const tail = text.slice(rest)
	const open = OPEN.exec(tail)
	// an opened block without its end is still streaming
	if (open && !/\n```[ \t]*(\n|$)/.test(tail.slice(open.index + open[0].length))) {
		push(tail.slice(0, open.index))
		out.push({ kind: "pending" })
	} else if (out.length === 0) {
		out.push({ kind: "text", text })
	} else {
		push(tail)
	}
	return out
}
