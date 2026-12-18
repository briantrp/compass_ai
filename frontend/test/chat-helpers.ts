import type { MessageItem, SourceItem } from "@/types/chat"

export function msg(over: Partial<MessageItem> = {}): MessageItem {
	return {
		name: "m1",
		role: "assistant",
		content: "Hello",
		tool_calls: [],
		sources: [],
		status: "done",
		error_kind: null,
		creation: "2026-12-18 10:00:00",
		...over,
	}
}

export const readable: SourceItem = { accessible: true, n: 1, doctype: "Sales Invoice", docname: "SINV-0001", label: "Invoice 0001" }
export const hidden: SourceItem = { accessible: false, n: 2 }
