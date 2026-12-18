export interface ReasoningStep {
	label: string
	description: string
}

/** A blank line separates thoughts; the first line of a thought is its title, the rest its detail. */
export function splitReasoning(text: string): ReasoningStep[] {
	return text
		.split(/\n\s*\n/)
		.map((part) => part.trim())
		.filter(Boolean)
		.map((part) => {
			const [first = "", ...rest] = part.split("\n")
			return { label: first.replace(/^\*\*(.*)\*\*$/, "$1").trim(), description: rest.join("\n").trim() }
		})
}
