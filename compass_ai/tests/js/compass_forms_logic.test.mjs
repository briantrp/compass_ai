import assert from "node:assert/strict";
import test from "node:test";

import {
	INITIAL_STATE,
	errorKindFromResponse,
	eventMatches,
	recordsAllowed,
	showAskButton,
	showSummaryButton,
	summaryReducer,
} from "../../public/js/compass_forms_logic.mjs";

const records = { modules: { desk: true, sales_team: true, selling: false }, custom: true };
const boot = { can_chat: true, ai_state: "active", summary_blocked_doctypes: ["User"], bubble_allowed: true, records };
const desk = { module: "Desk" };

test("T-US-04-1 summary button needs chat, active, doctype and a saved doc", () => {
	assert.equal(showSummaryButton(boot, "ToDo", false, desk), true);
	assert.equal(showSummaryButton(boot, "ToDo", true, desk), false);
	assert.equal(showSummaryButton(boot, "User", false, desk), false); // blocked
	assert.equal(showSummaryButton(boot, "Customer", false, desk), true); // everything else is on
	assert.equal(showSummaryButton(boot, "Compass Skill", false, desk), false);
	assert.equal(showSummaryButton({ ...boot, can_chat: false }, "ToDo", false, desk), false);
	assert.equal(showSummaryButton({ ...boot, ai_state: "off_ai" }, "ToDo", false, desk), false);
	assert.equal(showSummaryButton(undefined, "ToDo", false, desk), false);
	assert.equal(showSummaryButton({ ...boot, summary_blocked_doctypes: undefined }, "ToDo", false, desk), false);
});

test("no summary button for an app whose records are off, or for a single", () => {
	assert.equal(showSummaryButton(boot, "Quotation", false, { module: "Selling" }), false);
	assert.equal(showSummaryButton(boot, "ToDo", false, { ...desk, issingle: 1 }), false);
	assert.equal(showSummaryButton({ ...boot, records: undefined }, "ToDo", false, desk), false);
	assert.equal(showSummaryButton(boot, "ToDo", false), false); // no meta: unknown is off
});

test("recordsAllowed follows the server rule", () => {
	assert.equal(recordsAllowed(records, { module: "Sales-Team" }), true);
	assert.equal(recordsAllowed(records, { module: "Selling", custom: 1 }), false); // known module wins
	assert.equal(recordsAllowed(records, { module: "My Site", custom: 1 }), true);
	assert.equal(recordsAllowed({ ...records, custom: false }, { module: "My Site", custom: 1 }), false);
	assert.equal(recordsAllowed(records, { module: "My Site", custom: 0 }), false);
	assert.equal(recordsAllowed(records, { module: "constructor" }), false);
});

test("T-US-03-1 ask button needs bubble_allowed", () => {
	assert.equal(showAskButton(boot, false), true);
	assert.equal(showAskButton(boot, true), false);
	assert.equal(showAskButton({ bubble_allowed: false }, false), false);
	assert.equal(showAskButton(null, false), false);
});

test("eventMatches compares doctype and name", () => {
	assert.equal(eventMatches({ doctype: "ToDo", name: "1" }, "ToDo", "1"), true);
	assert.equal(eventMatches({ doctype: "ToDo", name: "2" }, "ToDo", "1"), false);
	assert.equal(eventMatches(null, "ToDo", "1"), false);
});

test("T-US-04-2 reducer: happy path, error, reject, timeout", () => {
	let s = summaryReducer(INITIAL_STATE, { type: "request" });
	assert.equal(s.phase, "waiting");
	assert.equal(summaryReducer(s, { type: "request" }), s); // double click
	const done = summaryReducer(s, { type: "event", status: "done", text: "hi" });
	assert.deepEqual(done, { phase: "done", text: "hi", errorKind: "", steps: [] });
	const err = summaryReducer(s, { type: "event", status: "error", errorKind: "too_long" });
	assert.equal(err.errorKind, "too_long");
	assert.equal(summaryReducer(s, { type: "event", status: "error" }).errorKind, "internal");
	assert.equal(summaryReducer(s, { type: "reject", errorKind: "ai_off" }).errorKind, "ai_off");
	assert.equal(summaryReducer(s, { type: "timeout" }).errorKind, "provider_error");
	s = summaryReducer(err, { type: "request" });
	assert.equal(s.phase, "waiting"); // retry after error
});

test("T-US-04-2 reducer ignores foreign events and late actions", () => {
	assert.equal(summaryReducer(INITIAL_STATE, { type: "event", status: "done", text: "x" }), INITIAL_STATE);
	const done = { phase: "done", text: "a", errorKind: "", steps: [] };
	assert.equal(summaryReducer(done, { type: "timeout" }), done);
	assert.equal(summaryReducer(done, { type: "reject" }), done);
	assert.equal(summaryReducer(undefined, { type: "other" }), INITIAL_STATE);
});

const msg = (text) => JSON.stringify([JSON.stringify({ message: text })]);

test("T-US-04-3 errorKindFromResponse", () => {
	assert.equal(errorKindFromResponse({ _server_messages: msg("ai_off: AI is off") }), "ai_off");
	assert.equal(errorKindFromResponse({ responseJSON: { _server_messages: msg("not_enabled: x") } }), "not_enabled");
	assert.equal(errorKindFromResponse({ _server_messages: msg("<div>limit_reached: x</div>") }), "limit_reached");
	assert.equal(errorKindFromResponse({ exc_type: "PermissionError" }), "not_permitted");
	assert.equal(errorKindFromResponse({ _server_messages: msg("boom") }), "internal");
	assert.equal(errorKindFromResponse({ _server_messages: "not json" }), "internal");
	assert.equal(errorKindFromResponse(undefined), "internal");
});

test("summary stream: deltas append in seq order, done replaces the text", () => {
	let s = summaryReducer(INITIAL_STATE, { type: "request" });
	s = summaryReducer(s, { type: "delta", requestId: "r1", seq: 0, text: "**Hel" });
	assert.equal(s.phase, "streaming");
	s = summaryReducer(s, { type: "delta", requestId: "r1", seq: 1, text: "lo**" });
	assert.equal(s.text, "**Hello**");
	assert.equal(summaryReducer(s, { type: "delta", requestId: "r1", seq: 1, text: "again" }).text, "**Hello**"); // duplicate
	const done = summaryReducer(s, { type: "event", status: "done", text: "Final", requestId: "r1" });
	assert.deepEqual(done, { phase: "done", text: "Final", errorKind: "", steps: [] });
});

test("summary stream: reset clears the text, a gap waits for done", () => {
	let s = summaryReducer(INITIAL_STATE, { type: "request" });
	s = summaryReducer(s, { type: "delta", requestId: "r1", seq: 0, text: "old" });
	s = summaryReducer(s, { type: "delta", requestId: "r1", seq: 1, text: "", reset: true });
	assert.equal(s.text, "");
	assert.equal(s.phase, "waiting");
	s = summaryReducer(s, { type: "delta", requestId: "r1", seq: 2, text: "new" });
	s = summaryReducer(s, { type: "delta", requestId: "r1", seq: 4, text: "lost 3" });
	assert.equal(s.text, "new");
	s = summaryReducer(s, { type: "delta", requestId: "r1", seq: 5, text: "ignored" });
	assert.equal(s.text, "new");
});

test("summary stream: other request ids and late deltas are ignored, an error discards the text", () => {
	let s = summaryReducer(INITIAL_STATE, { type: "request" });
	s = summaryReducer(s, { type: "delta", requestId: "r1", seq: 0, text: "a" });
	assert.equal(summaryReducer(s, { type: "delta", requestId: "r2", seq: 1, text: "b" }), s);
	assert.equal(summaryReducer(s, { type: "event", status: "done", text: "x", requestId: "r2" }), s);
	const err = summaryReducer(s, { type: "event", status: "error", errorKind: "provider_error", requestId: "r1" });
	assert.deepEqual(err, { phase: "error", text: "", errorKind: "provider_error", steps: [] });
	assert.equal(summaryReducer(err, { type: "delta", requestId: "r1", seq: 1, text: "late" }), err);
	assert.equal(summaryReducer(s, { type: "timeout" }).phase, "error");
});

test("next steps: tool steps open and close, the text streams after them, done keeps the steps", () => {
	let s = summaryReducer(INITIAL_STATE, { type: "request" });
	s = summaryReducer(s, { type: "step", requestId: "n1", tool: "search_records", status: "running" });
	s = summaryReducer(s, { type: "step", requestId: "n1", tool: "read_comments", status: "running" });
	s = summaryReducer(s, { type: "step", requestId: "n1", tool: "search_records", status: "ok" });
	s = summaryReducer(s, { type: "step", requestId: "n1", tool: "read_comments", status: "error" });
	assert.deepEqual(s.steps, [
		{ tool: "search_records", status: "ok" },
		{ tool: "read_comments", status: "error" },
	]);
	s = summaryReducer(s, { type: "delta", requestId: "n1", seq: 0, text: "1. Call the customer" });
	assert.equal(s.phase, "streaming");
	assert.equal(summaryReducer(s, { type: "step", requestId: "other", tool: "x", status: "running" }), s);
	const done = summaryReducer(s, { type: "event", status: "done", text: "1. Call", requestId: "n1" });
	assert.equal(done.steps.length, 2);
	assert.equal(summaryReducer(done, { type: "step", requestId: "n1", tool: "late", status: "running" }), done);
});
