import { __ } from "@/i18n/translate"

export type SummaryPhase = "waiting" | "streaming" | "done" | "error"
export type SummaryMode = "summary" | "next_steps"

/** What the desk form logic (compass_forms_logic.mjs reducer) hands to the dialog. */
export interface SummaryView {
	mode?: SummaryMode
	/** Tool steps of the next-steps job (name and state only). */
	steps?: { tool: string; status: "running" | "ok" | "error" }[]
	phase: SummaryPhase
	text: string
	errorKind: string
}

export function summaryErrorText(kind: string): string {
	switch (kind) {
		case "ai_off":
			return __("AI is switched off.")
		case "limit_reached":
			return __("The daily token limit is reached.")
		case "too_long":
			return __("The document is too long to summarise.")
		case "empty":
			return __("The document has no text to summarise.")
		case "provider_error":
			return __("The AI provider did not answer.")
		case "not_permitted":
			return __("This document may not be read.")
		case "not_enabled":
			return __("Summaries are not enabled for this document type.")
		default:
			return __("Something went wrong.")
	}
}
