import type { ActionItem } from "@/types/actions"
import { parseAction } from "./actions"
import { isErrorKind, isObj, parseSources } from "./chat"
import { REASONS, type ErrorKind, type Reason, type SourceItem } from "@/types/chat"

export const STALL_MS = 30_000

export interface ToolChipState {
	callId: string
	name: string
	summary: string
	status: "pending" | "running" | "ok" | "error"
	/** Set when the tool asked the user for a confirmation (write tools, later phases). */
	approval?: "requested" | "accepted" | "rejected"
	durationMs?: number
}

interface Base {
	conversation: string
	message: string
	seq: number
}

export type StreamEvent =
	| (Base & { type: "start" })
	| (Base & { type: "delta"; text: string })
	| (Base & { type: "reasoning"; text: string })
	| (Base & { type: "tool_start"; call_id: string; name: string; summary: string })
	| (Base & { type: "tool_end"; call_id: string; name: string; status: "ok" | "error"; duration_ms: number })
	| (Base & { type: "confirm_request"; call_id: string; name: string; summary: string })
	| (Base & { type: "confirm_result"; call_id: string; approved: boolean })
	| (Base & { type: "sources"; sources: SourceItem[] })
	| (Base & { type: "action"; action: ActionItem })
	| (Base & { type: "notice"; code: string })
	| (Base & { type: "done"; reason: Reason })
	| (Base & { type: "stopped" })
	| (Base & { type: "error"; error_kind: ErrorKind; error_id: string | null })

export type StreamState =
	| { status: "idle" }
	| { status: "waiting" }
	| {
			status: "streaming"
			text: string
			reasoning: string
			tools: ToolChipState[]
			sources: SourceItem[]
			notices: string[]
			degraded: boolean
	  }
	| { status: "done"; reason: Reason }
	| { status: "stopped" }
	| { status: "error"; kind: ErrorKind; errorId: string | null }

type Streaming = Extract<StreamState, { status: "streaming" }>

const isStr = (value: unknown): value is string => typeof value === "string"

export function parseStreamEvent(raw: unknown): StreamEvent | null {
	if (!isObj(raw)) return null
	const { conversation, message, seq, type } = raw
	if (!isStr(conversation) || !isStr(message) || typeof seq !== "number" || !isStr(type)) return null
	const base = { conversation, message, seq }
	switch (type) {
		case "start":
		case "stopped":
			return { ...base, type }
		case "delta":
		case "reasoning":
			return isStr(raw.text) ? { ...base, type, text: raw.text } : null
		case "tool_start":
			return isStr(raw.call_id) && isStr(raw.name) && isStr(raw.summary)
				? { ...base, type, call_id: raw.call_id, name: raw.name, summary: raw.summary }
				: null
		case "tool_end":
			if (!isStr(raw.call_id) || !isStr(raw.name) || typeof raw.duration_ms !== "number") return null
			if (raw.status !== "ok" && raw.status !== "error") return null
			return { ...base, type, call_id: raw.call_id, name: raw.name, status: raw.status, duration_ms: raw.duration_ms }
		case "confirm_request":
			return isStr(raw.call_id) && isStr(raw.name) && isStr(raw.summary)
				? { ...base, type, call_id: raw.call_id, name: raw.name, summary: raw.summary }
				: null
		case "confirm_result":
			return isStr(raw.call_id) && typeof raw.approved === "boolean"
				? { ...base, type, call_id: raw.call_id, approved: raw.approved }
				: null
		case "sources": {
			const sources = parseSources(raw.sources)
			return sources ? { ...base, type, sources } : null
		}
		case "action": {
			const action = parseAction(raw.action)
			return action ? { ...base, type, action } : null
		}
		case "notice":
			return isStr(raw.code) ? { ...base, type, code: raw.code } : null
		case "done": {
			const reason = REASONS.find((r) => r === raw.reason)
			return reason ? { ...base, type, reason } : null
		}
		case "error":
			if (!isErrorKind(raw.error_kind)) return null
			return { ...base, type, error_kind: raw.error_kind, error_id: isStr(raw.error_id) ? raw.error_id : null }
		default:
			return null
	}
}

export function emptyStreaming(): Streaming {
	return { status: "streaming", text: "", reasoning: "", tools: [], sources: [], notices: [], degraded: false }
}

function asStreaming(state: StreamState): Streaming {
	return state.status === "streaming" ? state : emptyStreaming()
}

function reduce(state: StreamState, event: StreamEvent): StreamState {
	const cur = asStreaming(state)
	switch (event.type) {
		case "start":
			return emptyStreaming()
		case "delta":
			return cur.degraded ? cur : { ...cur, text: cur.text + event.text }
		case "reasoning":
			return cur.degraded ? cur : { ...cur, reasoning: cur.reasoning + event.text }
		case "tool_start":
			return {
				...cur,
				tools: [...cur.tools, { callId: event.call_id, name: event.name, summary: event.summary, status: "running" }],
			}
		case "confirm_request":
			return {
				...cur,
				tools: [
					...cur.tools,
					{ callId: event.call_id, name: event.name, summary: event.summary, status: "pending", approval: "requested" },
				],
			}
		case "confirm_result":
			return {
				...cur,
				tools: cur.tools.map((tool) =>
					tool.callId === event.call_id
						? { ...tool, approval: event.approved ? "accepted" : "rejected", status: event.approved ? "running" : "error" }
						: tool,
				),
			}
		case "tool_end":
			return {
				...cur,
				tools: cur.tools.map((tool) =>
					tool.callId === event.call_id ? { ...tool, status: event.status, durationMs: event.duration_ms } : tool,
				),
			}
		case "sources":
			return { ...cur, sources: event.sources }
		// the card is kept by useActions; here the event only counts its seq
		case "action":
			return cur
		case "notice":
			return cur.notices.includes(event.code) ? cur : { ...cur, notices: [...cur.notices, event.code] }
		case "done":
			return { status: "done", reason: event.reason }
		case "stopped":
			return { status: "stopped" }
		case "error":
			return { status: "error", kind: event.error_kind, errorId: event.error_id }
	}
}

/**
 * Pure reducer for one message. `seq` counts from 0 per message (a `start` always has 0),
 * so `lastSeq` is -1 before the first event. The final text always comes from API-04, never from the deltas.
 */
export function applyEvent(
	state: StreamState,
	event: StreamEvent,
	lastSeq: number,
): { state: StreamState; lastSeq: number; gap: boolean } {
	if (event.seq <= lastSeq) return { state, lastSeq, gap: false }
	const gap = event.seq > lastSeq + 1
	const base = gap ? { ...asStreaming(state), degraded: true } : state
	return { state: reduce(base, event), lastSeq: event.seq, gap }
}

/** Joins deltas until the next animation frame so markdown renders at most once per frame (PERF-08). */
export function createFrameBatcher(
	flush: (text: string) => void,
	raf: (cb: () => void) => number = (cb) => window.requestAnimationFrame(cb),
	caf: (id: number) => void = (id) => window.cancelAnimationFrame(id),
): { push(text: string): void; cancel(): void } {
	let buffer = ""
	let pending: number | null = null
	return {
		push(text) {
			buffer += text
			if (pending !== null) return
			pending = raf(() => {
				pending = null
				const out = buffer
				buffer = ""
				flush(out)
			})
		},
		cancel() {
			if (pending !== null) caf(pending)
			pending = null
			buffer = ""
		},
	}
}
