// Adapted from AI Elements Vue (Apache License 2.0, Copyright 2025 cwandev), see THIRD-PARTY-NOTICES.md.
// Changed: the AI SDK types are replaced by the two shapes Compass needs (no `ai` package).

/** Where a tool call stands, following the AI SDK names so the Confirmation parts stay recognisable. */
export type ToolState =
	| "input-streaming"
	| "input-available"
	| "approval-requested"
	| "approval-responded"
	| "output-available"
	| "output-error"
	| "output-denied"

export interface TokenUsage {
	inputTokens?: number
	outputTokens?: number
	reasoningTokens?: number
	cachedInputTokens?: number
	totalTokens?: number
}
