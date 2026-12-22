// Pure logic for the form button and the summary dialog (P27). No Frappe call in here,
// so Node can test it and esbuild can bundle it.

export const SUMMARY_CLIENT_TIMEOUT_MS = 120000; // client timeout from DD 12
const SERVER_CODES = ["ai_off", "not_enabled", "limit_reached"];

export const INITIAL_STATE = Object.freeze({ phase: "idle", text: "", errorKind: "", steps: [] });

// Same rule as app_access.py: the app of the module decides, a custom DocType in a module that no app
// ships follows the Frappe switch, anything unknown is off.
export function recordsAllowed(records, meta) {
	const module = String(meta?.module ?? "").replace(/[ -]/g, "_").toLowerCase(); // as frappe.scrub
	const modules = records?.modules ?? {};
	if (Object.hasOwn(modules, module)) return modules[module] === true;
	return !!meta?.custom && records?.custom === true;
}

export function showSummaryButton(boot, doctype, isNew, meta) {
	return (
		boot?.can_chat === true &&
		boot.ai_state === "active" &&
		Array.isArray(boot.summary_blocked_doctypes) &&
		!boot.summary_blocked_doctypes.includes(doctype) &&
		!String(doctype).startsWith("Compass ") &&
		!meta?.issingle &&
		recordsAllowed(boot.records, meta) &&
		!isNew
	);
}

export function showAskButton(boot, isNew) {
	return boot?.bubble_allowed === true && !isNew;
}

// Match by doctype and name, not request_id: a double click returns no job (deduplicate)
export function eventMatches(payload, doctype, name) {
	return !!payload && payload.doctype === doctype && payload.name === name;
}

function firstMessages(response) {
	const raw = response?._server_messages ?? response?.responseJSON?._server_messages;
	if (!raw) return [];
	try {
		const list = typeof raw === "string" ? JSON.parse(raw) : raw;
		return list.map((item) => {
			try {
				const parsed = typeof item === "string" ? JSON.parse(item) : item;
				return String(parsed?.message ?? "");
			} catch {
				return String(item);
			}
		});
	} catch {
		return [];
	}
}

export function errorKindFromResponse(response) {
	for (const message of firstMessages(response)) {
		const plain = message.replace(/<[^>]*>/g, "").trim();
		const code = SERVER_CODES.find((c) => plain.startsWith(`${c}:`));
		if (code) return code;
	}
	const excType = response?.exc_type ?? response?.responseJSON?.exc_type;
	if (excType === "PermissionError") return "not_permitted";
	return "internal";
}

// "waiting" until the first delta, "streaming" while text arrives, then "done" or "error".
const ACTIVE = ["waiting", "streaming"];
const isActive = (state) => ACTIVE.includes(state.phase);
const fresh = () => ({ phase: "waiting", text: "", errorKind: "", steps: [], requestId: "", seq: -1, gap: false });

// A late or foreign event carries another request_id than the one this dialog follows.
function foreign(state, requestId) {
	return !!state.requestId && !!requestId && state.requestId !== requestId;
}

function applyDelta(state, action) {
	if (foreign(state, action.requestId)) return state;
	const requestId = state.requestId || action.requestId || "";
	if (action.reset) return { ...state, phase: "waiting", text: "", requestId, seq: action.seq, gap: false };
	if (state.gap || action.seq <= state.seq) return state; // duplicate or after a gap: done carries the full text
	// a missing delta would leave a hole in the text, so the rest waits for the authoritative done event
	if (action.seq !== state.seq + 1) return { ...state, requestId, gap: true };
	return { ...state, phase: "streaming", text: state.text + (action.text ?? ""), requestId, seq: action.seq };
}

// Tool steps of the next-steps job: "running" opens a step, "ok" or "error" closes the last open one of that tool.
function applyStep(state, action) {
	if (foreign(state, action.requestId)) return state;
	const requestId = state.requestId || action.requestId || "";
	const steps = [...(state.steps ?? [])];
	if (action.status === "running") {
		steps.push({ tool: action.tool, status: "running" });
	} else {
		const index = steps.findLastIndex((step) => step.tool === action.tool && step.status === "running");
		if (index >= 0) steps[index] = { tool: action.tool, status: action.status === "error" ? "error" : "ok" };
	}
	return { ...state, steps, requestId };
}

export function summaryReducer(state, action) {
	const current = state ?? INITIAL_STATE;
	switch (action.type) {
		case "request":
			if (isActive(current)) return current; // same dialog, no second call
			return fresh();
		case "delta":
			if (!isActive(current)) return current; // after done, error or timeout: ignore
			return applyDelta(current, action);
		case "step":
			if (!isActive(current)) return current;
			return applyStep(current, action);
		case "event":
			if (!isActive(current) || foreign(current, action.requestId)) return current; // foreign event
			// done replaces the streamed text completely; an error discards it
			if (action.status === "done") return { phase: "done", text: action.text ?? "", errorKind: "", steps: current.steps ?? [] };
			return { phase: "error", text: "", errorKind: action.errorKind || "internal", steps: current.steps ?? [] };
		case "reject":
			if (!isActive(current)) return current;
			return { phase: "error", text: "", errorKind: action.errorKind || "internal", steps: [] };
		case "timeout":
			if (!isActive(current)) return current;
			return { phase: "error", text: "", errorKind: "provider_error", steps: current.steps ?? [] };
		default:
			return current;
	}
}
