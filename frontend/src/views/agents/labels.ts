import { errorKindText } from "@/api/errors"
import { __ } from "@/i18n/translate"
import type { RunStatus, Schedule } from "@/types/agents"
import type { ErrorKind, SourceItem } from "@/types/chat"

export function scheduleText(schedule: Schedule): string {
	if (schedule === "hourly") return __("Hourly")
	return schedule === "daily" ? __("Daily") : __("Weekly")
}

export function statusText(status: RunStatus): string {
	switch (status) {
		case "queued":
			return __("Queued")
		case "running":
			return __("Running")
		case "waiting_approval":
			return __("Waiting for approval")
		case "done":
			return __("Done")
		default:
			return __("Failed")
	}
}

export function actionStatusText(status: string): string {
	switch (status) {
		case "pending":
			return __("Pending")
		case "approved":
			return __("Approved")
		case "rejected":
			return __("Rejected")
		case "executed":
			return __("Executed")
		case "failed":
			return __("Failed")
		case "expired":
			return __("Expired")
		default:
			return status
	}
}

const PROVIDER_ERRORS: readonly string[] = [
	"auth",
	"timeout",
	"rate_limit",
	"context_length",
	"content_filter",
	"unreachable",
	"bad_response",
	"egress_blocked",
	"ai_off",
]

/** Run errors and stop reasons are short codes; an unknown one is shown as it is. */
export function runErrorText(code: string): string {
	if (code === "owner_disabled") return __("The user account of the owner is disabled.")
	if (code === "role_lost") return __("The owner no longer has the role that agents need.")
	if (code === "limit_reached" || code === "budget") return __("Your daily AI limit is reached. It resets tomorrow.")
	if (PROVIDER_ERRORS.includes(code)) return errorKindText(code as ErrorKind)
	return __("The run failed ({0}).", [code])
}

export type ReadableSource = Extract<SourceItem, { accessible: true }>

/** The text of a result with every [n] that has a readable source as its own part; all other text stays as it is. */
export function citedParts(text: string, sources: SourceItem[]): { text: string; source?: ReadableSource }[] {
	const readable = new Map<string, ReadableSource>(sources.flatMap((s) => (s.accessible ? [[`[${s.n}]`, s] as const] : [])))
	return text
		.split(/(\[\d{1,3}\])/)
		.filter((part) => part !== "")
		.map((part) => ({ text: part, source: readable.get(part) }))
}

export function sourceName(source: ReadableSource): string {
	return `[${source.n}] ${source.label}, ${source.doctype}`
}

/** Server datetimes come as "YYYY-MM-DD HH:MM:SS.ffffff" in the site time zone. */
export function shortTime(value: string): string {
	return value.slice(0, 16)
}
