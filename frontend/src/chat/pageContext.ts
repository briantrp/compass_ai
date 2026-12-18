import type { PageContext } from "@/types/chat"

/** The desk translates DocType names into its messages; outside the desk the name stays as it is. */
export function docTypeLabel(doctype: string): string {
	return window.frappe?._messages?.[doctype] ?? window.translatedMessages?.[doctype] ?? doctype
}

export function contextKey(context: PageContext | null): string {
	return context ? `${context.doctype}\u0000${context.name}` : ""
}
