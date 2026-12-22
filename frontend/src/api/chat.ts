import { parseBootData } from "@/boot"
import type { BootData } from "@/types/boot"
import {
	ERROR_KINDS,
	type ConversationItem,
	type ErrorKind,
	type MessageItem,
	type MessageStatus,
	type Page,
	type SourceItem,
	type ToolCallInfo,
} from "@/types/chat"
import { callMethod, type ApiResult } from "./client"

const BASE = "compass_ai.api.chat"
const STATUSES: readonly string[] = ["running", "done", "stopped", "error"]

type Obj = Record<string, unknown>

export function isObj(value: unknown): value is Obj {
	return typeof value === "object" && value !== null && !Array.isArray(value)
}

const isStr = (value: unknown): value is string => typeof value === "string"
const isNum = (value: unknown): value is number => typeof value === "number"
const strOrNull = (value: unknown): value is string | null => value === null || isStr(value)

export function isErrorKind(value: unknown): value is ErrorKind {
	return isStr(value) && ERROR_KINDS.some((kind) => kind === value)
}

export function parseSource(raw: unknown): SourceItem | null {
	if (!isObj(raw) || !isNum(raw.n)) return null
	if (raw.accessible === false) return { accessible: false, n: raw.n }
	const { doctype, docname, label } = raw
	// accessible defaults to true: the realtime event only carries readable sources
	if (!isStr(doctype) || !isStr(docname) || !isStr(label)) return null
	return { accessible: true, n: raw.n, doctype, docname, label }
}

export function parseSources(raw: unknown): SourceItem[] | null {
	if (!Array.isArray(raw)) return null
	const out: SourceItem[] = []
	for (const entry of raw) {
		const source = parseSource(entry)
		if (!source) return null
		out.push(source)
	}
	return out
}

function parseToolCall(raw: unknown): ToolCallInfo | null {
	if (!isObj(raw)) return null
	const { name, summary, status, duration_ms } = raw
	if (!isStr(name) || !isStr(summary) || !isNum(duration_ms)) return null
	if (status !== "ok" && status !== "error") return null
	return { name, summary, status, duration_ms }
}

function parseToolCalls(raw: unknown): ToolCallInfo[] | null {
	if (raw === null || raw === undefined) return []
	if (!Array.isArray(raw)) return null
	const out: ToolCallInfo[] = []
	for (const entry of raw) {
		const call = parseToolCall(entry)
		if (!call) return null
		out.push(call)
	}
	return out
}

export function parseMessage(raw: unknown): MessageItem | null {
	if (!isObj(raw)) return null
	const { name, role, content, status, error_kind, creation } = raw
	if (!isStr(name) || !isStr(creation)) return null
	if (role !== "user" && role !== "assistant") return null
	if (!isStr(content) || !isStr(status) || !STATUSES.includes(status)) return null
	// Frappe stores an unset Select as "": that is the same as no error
	const kind = error_kind === "" || error_kind === undefined ? null : error_kind
	if (kind !== null && !isErrorKind(kind)) return null
	const tool_calls = parseToolCalls(raw.tool_calls)
	const sources = raw.sources === null || raw.sources === undefined ? [] : parseSources(raw.sources)
	if (!tool_calls || !sources) return null
	return {
		name,
		role,
		content,
		tool_calls,
		sources,
		// the guard above narrows to the literal union
		status: status as MessageStatus,
		error_kind: kind,
		creation,
		reasoning: isStr(raw.reasoning) ? raw.reasoning : "",
		page_context:
			isStr(raw.context_doctype) && isStr(raw.context_name) && raw.context_accessible !== false
				? { doctype: raw.context_doctype, name: raw.context_name }
				: null,
	}
}

function parseConversation(raw: unknown): ConversationItem | null {
	if (!isObj(raw)) return null
	const { name, title, last_message_at, context_doctype, context_name, context_accessible } = raw
	if (!isStr(name) || !isStr(title) || !isStr(last_message_at)) return null
	if (!strOrNull(context_doctype) || !strOrNull(context_name)) return null
	if (typeof context_accessible !== "boolean") return null
	return { name, title, last_message_at, context_doctype, context_name, context_accessible }
}

export function parsePage<T>(raw: unknown, item: (value: unknown) => T | null): Page<T> | null {
	if (!isObj(raw) || !Array.isArray(raw.items)) return null
	const { start, page_length, has_more } = raw
	if (!isNum(start) || !isNum(page_length) || typeof has_more !== "boolean") return null
	const items: T[] = []
	for (const entry of raw.items) {
		const parsed = item(entry)
		if (parsed === null) return null
		items.push(parsed)
	}
	return { items, start, page_length, has_more }
}

export interface SendResult {
	conversation: string
	user_message: string
	assistant_message: string
	job_id: string
	/** What the server made of the page context: ok, not_permitted, not_found or none. */
	context_status: string
	/** Kinds the server redacted before it stored the question; missing when it stored the text as sent. */
	redacted?: string[]
}

function parseSendResult(raw: unknown): SendResult | null {
	if (!isObj(raw)) return null
	const { conversation, user_message, assistant_message, job_id } = raw
	if (!isStr(conversation) || !isStr(user_message) || !isStr(assistant_message) || !isStr(job_id)) {
		return null
	}
	return {
		conversation,
		user_message,
		assistant_message,
		job_id,
		context_status: isStr(raw.context_status) ? raw.context_status : "none",
		...(Array.isArray(raw.redacted) ? { redacted: raw.redacted.filter(isStr) } : {}),
	}
}

export function sendMessage(args: {
	conversation: string | null
	text: string
	contextDoctype?: string
	contextName?: string
	/** The page the user is on; null removes it, undefined sends nothing. */
	pageContext?: { doctype: string; name: string } | null
	/** The chat provider picked in the model selector; the server falls back to the default if it is not active. */
	provider?: string | null
}): Promise<ApiResult<SendResult>> {
	const body: Record<string, unknown> = { conversation: args.conversation, text: args.text }
	if (args.contextDoctype && args.contextName) {
		body.context_doctype = args.contextDoctype
		body.context_name = args.contextName
	}
	if (args.pageContext !== undefined) body.context = args.pageContext
	if (args.provider) body.provider = args.provider
	return callMethod(`${BASE}.send_message`, body, { http: "POST", parse: parseSendResult })
}

/** Allow or Deny for a tool that asked for confirmation. */
export function confirmTool(message: string, callId: string, approve: boolean): Promise<ApiResult<{ ok: true }>> {
	return callMethod(
		`${BASE}.confirm_tool`,
		{ message, call_id: callId, approve: approve ? 1 : 0 },
		{ http: "POST", parse: (raw) => (isObj(raw) ? { ok: true as const } : null) },
	)
}

export function stopMessage(message: string): Promise<ApiResult<{ status: string }>> {
	return callMethod(
		`${BASE}.stop`,
		{ message },
		{ http: "POST", parse: (raw) => (isObj(raw) && isStr(raw.status) ? { status: raw.status } : null) },
	)
}

export function listConversations(
	start: number,
	pageLength: number,
): Promise<ApiResult<Page<ConversationItem>>> {
	return callMethod(
		`${BASE}.list_conversations`,
		{ start, page_length: pageLength },
		{ http: "GET", parse: (raw) => parsePage(raw, parseConversation) },
	)
}

export function getMessages(
	conversation: string,
	start: number,
	pageLength: number,
): Promise<ApiResult<Page<MessageItem>>> {
	return callMethod(
		`${BASE}.get_messages`,
		{ conversation, start, page_length: pageLength },
		{ http: "GET", parse: (raw) => parsePage(raw, parseMessage) },
	)
}

export function deleteConversation(conversation: string): Promise<ApiResult<{ deleted: true }>> {
	return callMethod(
		`${BASE}.delete_conversation`,
		{ conversation },
		{ http: "POST", parse: (raw) => (isObj(raw) && raw.deleted === true ? { deleted: true as const } : null) },
	)
}

export function loadBoot(): Promise<ApiResult<BootData>> {
	return callMethod(`${BASE}.boot`, {}, { http: "GET", parse: parseBootData })
}
