import { describe, expect, it } from "vitest"
import {
	STALL_MS,
	applyEvent,
	emptyStreaming,
	parseStreamEvent,
	type StreamEvent,
	type StreamState,
} from "@/api/stream"

const base = { conversation: "c", message: "m" }
const ev = (seq: number, rest: Record<string, unknown>) => {
	const parsed = parseStreamEvent({ ...base, seq, ...rest })
	if (!parsed) throw new Error("event did not parse")
	return parsed
}

function run(events: StreamEvent[], from: StreamState = { status: "waiting" }) {
	let state = from
	let last = -1
	let gap = false
	for (const event of events) {
		const next = applyEvent(state, event, last)
		state = next.state
		last = next.lastSeq
		gap = gap || next.gap
	}
	return { state, last, gap }
}

describe("parseStreamEvent", () => {
	it("parses every type of the contract and rejects bad shapes", () => {
		expect(ev(0, { type: "start" }).type).toBe("start")
		expect(ev(1, { type: "delta", text: "a" })).toMatchObject({ text: "a" })
		expect(ev(2, { type: "tool_end", call_id: "1", name: "n", status: "ok", duration_ms: 3 }).type).toBe("tool_end")
		expect(ev(3, { type: "done", reason: "done", tokens_in: 1, tokens_out: 2 }).type).toBe("done")
		expect(parseStreamEvent({ ...base, seq: 1, type: "delta" })).toBeNull()
		expect(parseStreamEvent({ ...base, seq: "1", type: "start" })).toBeNull()
		expect(parseStreamEvent({ ...base, seq: 1, type: "nope" })).toBeNull()
		expect(parseStreamEvent({ ...base, seq: 1, type: "error", error_kind: "weird" })).toBeNull()
		expect(parseStreamEvent(null)).toBeNull()
	})
})

describe("applyEvent", () => {
	it("runs start, delta, reasoning, tools, sources to done in order", () => {
		const { state, gap } = run([
			ev(0, { type: "start" }),
			ev(1, { type: "reasoning", text: "hm" }),
			ev(2, { type: "tool_start", call_id: "1", name: "get_doc", summary: "ToDo T1" }),
			ev(3, { type: "tool_end", call_id: "1", name: "get_doc", status: "ok", duration_ms: 5 }),
			ev(4, { type: "delta", text: "Hel" }),
			ev(5, { type: "delta", text: "lo" }),
			ev(6, { type: "sources", sources: [{ accessible: true, n: 1, doctype: "ToDo", docname: "T1", label: "T1" }] }),
			ev(7, { type: "notice", code: "context_cut" }),
		])
		expect(gap).toBe(false)
		expect(state).toMatchObject({ status: "streaming", text: "Hello", reasoning: "hm", notices: ["context_cut"] })
		if (state.status === "streaming") {
			expect(state.tools).toEqual([{ callId: "1", name: "get_doc", summary: "ToDo T1", status: "ok", durationMs: 5 }])
			expect(state.sources).toHaveLength(1)
		}
		expect(run([ev(0, { type: "start" }), ev(1, { type: "done", reason: "done" })]).state).toEqual({ status: "done", reason: "done" })
		expect(run([ev(0, { type: "start" }), ev(1, { type: "stopped" })]).state).toEqual({ status: "stopped" })
		expect(run([ev(0, { type: "start" }), ev(1, { type: "error", error_kind: "internal", error_id: "E1" })]).state).toEqual({
			status: "error",
			kind: "internal",
			errorId: "E1",
		})
	})

	it("drops duplicate and old seq", () => {
		const first = applyEvent({ status: "waiting" }, ev(0, { type: "start" }), -1)
		const d1 = applyEvent(first.state, ev(1, { type: "delta", text: "a" }), first.lastSeq)
		const dup = applyEvent(d1.state, ev(1, { type: "delta", text: "a" }), d1.lastSeq)
		const old = applyEvent(dup.state, ev(0, { type: "delta", text: "z" }), dup.lastSeq)
		expect(old.state).toBe(d1.state)
		expect(old.lastSeq).toBe(1)
	})

	it("marks a gap as degraded and ignores later deltas", () => {
		const { state, gap } = run([
			ev(0, { type: "start" }),
			ev(1, { type: "delta", text: "a" }),
			ev(5, { type: "delta", text: "late" }),
			ev(6, { type: "delta", text: "later" }),
		])
		expect(gap).toBe(true)
		expect(state).toMatchObject({ status: "streaming", degraded: true, text: "a" })
	})

	it("start resets the buffer", () => {
		const dirty = { ...emptyStreaming(), text: "old" }
		const { state } = run([ev(0, { type: "start" })], dirty)
		expect(state).toMatchObject({ text: "" })
	})

	it("has a stall limit of 30 seconds", () => {
		expect(STALL_MS).toBe(30_000)
	})
})
