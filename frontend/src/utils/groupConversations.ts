import type { ConversationItem } from "@/types/chat"

export type ConversationGroupKey = "today" | "yesterday" | "week" | "older"

export interface ConversationGroup {
	key: ConversationGroupKey
	items: ConversationItem[]
}

const WEEK_DAYS = 7
const ORDER: readonly ConversationGroupKey[] = ["today", "yesterday", "week", "older"]

function startOfDay(date: Date): number {
	return new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime()
}

/** Frappe sends "2026-12-18 10:00:00.123"; both that and ISO strings must parse. */
function parseTime(value: string): Date {
	return new Date(value.includes("T") ? value : value.replace(" ", "T"))
}

export function groupKeyFor(value: string, now: Date): ConversationGroupKey {
	const when = parseTime(value)
	if (Number.isNaN(when.getTime())) return "older"
	const days = Math.round((startOfDay(now) - startOfDay(when)) / 86_400_000)
	if (days <= 0) return "today"
	if (days === 1) return "yesterday"
	return days <= WEEK_DAYS ? "week" : "older"
}

/** Keeps the incoming order (newest first) inside each group and drops empty groups. */
export function groupConversations(items: readonly ConversationItem[], now: Date = new Date()): ConversationGroup[] {
	const buckets = new Map<ConversationGroupKey, ConversationItem[]>(ORDER.map((key) => [key, []]))
	for (const item of items) buckets.get(groupKeyFor(item.last_message_at, now))?.push(item)
	return ORDER.map((key) => ({ key, items: buckets.get(key) ?? [] })).filter((group) => group.items.length > 0)
}
