export type MessageStatus = "running" | "done" | "stopped" | "error"
export type ErrorKind =
	| "auth"
	| "timeout"
	| "rate_limit"
	| "context_length"
	| "content_filter"
	| "unreachable"
	| "bad_response"
	| "egress_blocked"
	| "budget"
	| "ai_off"
	| "interrupted"
	| "empty_answer"
	| "internal"
export type Reason = "done" | "stopped" | "step_limit" | "tool_limit" | "budget" | "error"

export interface Page<T> {
	items: T[]
	start: number
	page_length: number
	has_more: boolean
}

export interface ConversationItem {
	name: string
	title: string
	last_message_at: string
	context_doctype: string | null
	context_name: string | null
	context_accessible: boolean
}

export type SourceItem =
	| { accessible: true; n: number; doctype: string; docname: string; label: string }
	| { accessible: false; n: number }

export interface ToolCallInfo {
	name: string
	summary: string
	status: "ok" | "error"
	duration_ms: number
}

export interface PageContext {
	doctype: string
	name: string
}

export interface MessageItem {
	name: string
	role: "user" | "assistant"
	content: string
	tool_calls: ToolCallInfo[]
	sources: SourceItem[]
	status: MessageStatus
	error_kind: ErrorKind | null
	creation: string
	/** The document the user looked at when asking (only on user messages, only while still readable). */
	page_context?: PageContext | null
	/** Stored thinking text of an assistant message; empty for older messages. */
	reasoning?: string
}

export const ERROR_KINDS: readonly ErrorKind[] = [
	"auth",
	"timeout",
	"rate_limit",
	"context_length",
	"content_filter",
	"unreachable",
	"bad_response",
	"egress_blocked",
	"budget",
	"ai_off",
	"interrupted",
	"empty_answer",
	"internal",
]
export const REASONS: readonly Reason[] = ["done", "stopped", "step_limit", "tool_limit", "budget", "error"]
