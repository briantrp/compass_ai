export interface PlanItem {
	done: boolean
	label: string
}

export interface ExtractedPlan {
	/** The answer text without the task list. */
	text: string
	items: PlanItem[]
}

const TASK = /^\s*[-*]\s+\[( |x|X)\]\s+(.+?)\s*$/

/** The first run of at least two Markdown task lines (`- [ ]`, `- [x]`) is a plan; any other text stays text. */
export function extractPlan(text: string): ExtractedPlan | null {
	const lines = text.split("\n")
	let start = -1
	let end = -1
	for (let i = 0; i < lines.length; i++) {
		if (TASK.test(lines[i]!)) {
			if (start < 0) start = i
			end = i
		} else if (start >= 0 && lines[i]!.trim() !== "") {
			break
		} else if (start >= 0) {
			// a blank line inside the run is tolerated only if more tasks follow
			if (!TASK.test(lines[i + 1] ?? "")) break
		}
	}
	if (start < 0) return null
	const items = lines
		.slice(start, end + 1)
		.map((line) => TASK.exec(line))
		.filter((m): m is RegExpExecArray => m !== null)
		.map((m) => ({ done: m[1] !== " ", label: m[2]! }))
	if (items.length < 2) return null
	const rest = [...lines.slice(0, start), ...lines.slice(end + 1)].join("\n").replace(/\n{3,}/g, "\n\n").trim()
	return { text: rest, items }
}
