// Desk form buttons "Summarise", "Suggest next steps" and "Ask Compass" plus the summary dialog (P27).
// Convenience only: every check runs again on the server (API-07). The panel renders model output through DOMPurify.
import * as logic from "./compass_forms_logic.mjs";

const dialogs = new Map(); // one panel per doctype and name; it shows the summary or the next steps
let registered = false;

const KINDS = {
	summary: { method: "compass_ai.api.summary.request" },
	next_steps: { method: "compass_ai.api.summary.request_next_steps" },
};

// The dialog is a Vue panel from the bubble bundle (own shadow root, same look as the chat). This file keeps
// the state machines and the requests; the panel only shows the state it is given.
function paint(entry) {
	if (!entry.panel) return;
	const { phase, text, errorKind, steps } = entry.states[entry.mode];
	entry.panel.update({ mode: entry.mode, phase, text, errorKind, steps: steps ?? [] });
}

function dispatch(entry, kind, action) {
	entry.states[kind] = logic.summaryReducer(entry.states[kind], action);
	const phase = entry.states[kind].phase;
	if (phase !== "waiting" && phase !== "streaming") clearTimeout(entry.timers[kind]);
	paint(entry);
}

// @font-face does not work inside a shadow root, so the rules go into the document head.
function addFonts(href) {
	if (!href || document.head.querySelector("link[data-compass-fonts]")) return;
	const link = document.createElement("link");
	link.rel = "stylesheet";
	link.href = href;
	link.setAttribute("data-compass-fonts", "");
	document.head.append(link);
}

async function openPanel(entry, key) {
	const assets = frappe.boot.compass.assets;
	addFonts(assets.fonts_css);
	const [, styles] = await Promise.all([
		import(/* @vite-ignore */ assets.bubble_js),
		Promise.all((assets.bubble_css || []).map((url) => fetch(url).then((r) => (r.ok ? r.text() : Promise.reject(r))))),
	]);
	entry.panel = await window.compassBubble.openSummary({
		styles,
		doctype: entry.doctype,
		name: entry.name,
		// the button under the summary text asks for the next steps in the same dialog
		onNextSteps: () => request(entry, "next_steps"),
		onClose: () => {
			clearTimeout(entry.timers.summary);
			clearTimeout(entry.timers.next_steps);
			dialogs.delete(key);
		},
	});
	paint(entry);
}

function entryFor(frm) {
	ensureListening();
	const key = `${frm.doctype}\u0000${frm.doc.name}`;
	let entry = dialogs.get(key);
	if (!entry) {
		entry = {
			panel: null,
			mode: "summary",
			states: { summary: logic.INITIAL_STATE, next_steps: logic.INITIAL_STATE },
			timers: { summary: null, next_steps: null },
			doctype: frm.doctype,
			name: frm.doc.name,
		};
		dialogs.set(key, entry);
		const created = entry;
		openPanel(created, key).catch(() => {
			clearTimeout(created.timers.summary);
			clearTimeout(created.timers.next_steps);
			dialogs.delete(key);
			frappe.show_alert({ message: __("Chat could not be started"), indicator: "red" });
		});
	}
	return entry;
}

function request(entry, kind) {
	entry.mode = kind;
	const state = entry.states[kind];
	if (state.phase === "waiting" || state.phase === "streaming") return paint(entry); // same dialog, no second call
	dispatch(entry, kind, { type: "request" });
	entry.timers[kind] = setTimeout(() => dispatch(entry, kind, { type: "timeout" }), logic.SUMMARY_CLIENT_TIMEOUT_MS);
	frappe.call({
		method: KINDS[kind].method,
		type: "POST",
		args: { doctype: entry.doctype, name: entry.name },
		silent: true,
		error: (response) =>
			dispatch(entry, kind, { type: "reject", errorKind: logic.errorKindFromResponse(response) }),
	});
}

function startSummary(frm) {
	request(entryFor(frm), "summary");
}

function startNextSteps(frm) {
	request(entryFor(frm), "next_steps");
}

// One handler per event type: the event names of the two jobs differ, the payloads match by doctype and name.
function forEntries(payload, handler) {
	for (const entry of dialogs.values()) {
		if (logic.eventMatches(payload, entry.doctype, entry.name)) handler(entry);
	}
}

function onDone(kind) {
	return (payload) =>
		forEntries(payload, (entry) =>
			dispatch(entry, kind, {
				type: "event",
				status: payload.status,
				text: payload.text,
				errorKind: payload.error_kind,
				requestId: payload.request_id,
			}),
		);
}

// New section of the streamed text; the done event replaces the whole text at the end.
function onDelta(kind) {
	return (payload) =>
		forEntries(payload, (entry) =>
			dispatch(entry, kind, {
				type: "delta",
				requestId: payload.request_id,
				seq: payload.seq,
				text: payload.text,
				reset: payload.reset === true,
			}),
		);
}

function onNextStepsStep(payload) {
	forEntries(payload, (entry) =>
		dispatch(entry, "next_steps", {
			type: "step",
			requestId: payload.request_id,
			tool: payload.tool,
			status: payload.status,
		}),
	);
}

// four-point star as DOM nodes, no innerHTML
const SVG_NS = "http://www.w3.org/2000/svg";
function starIcon() {
	const svg = document.createElementNS(SVG_NS, "svg");
	svg.setAttribute("viewBox", "0 0 24 24");
	svg.setAttribute("width", "14");
	svg.setAttribute("height", "14");
	svg.setAttribute("aria-hidden", "true");
	svg.classList.add("compass-star");
	svg.style.cssText = "margin-right:6px;vertical-align:-2px;fill:currentColor";
	const path = document.createElementNS(SVG_NS, "path");
	path.setAttribute("d", "M12 2l2.4 6.6L21 11l-6.6 2.4L12 20l-2.4-6.6L3 11l6.6-2.4z");
	svg.appendChild(path);
	return svg;
}

function decorateGroup(frm) {
	const group = frm.page.get_inner_group_button(GROUP);
	const button = group && group.find("button").first()[0];
	// the group button already holds a chevron svg, so the star is marked by its own class
	if (button && !button.querySelector(".compass-star")) button.prepend(starIcon());
}

const GROUP = __("Compass");

frappe.ui.form.on("*", {
	refresh(frm) {
		ensureListening();
		const boot = frappe.boot.compass;
		if (logic.showSummaryButton(boot, frm.doctype, frm.is_new())) {
			frm.add_custom_button(__("Summarise"), () => startSummary(frm), GROUP);
		}
		if (logic.showAskButton(boot, frm.is_new()) && window.compassLauncher) {
			frm.add_custom_button(
				__("Ask Compass"),
				() => window.compassLauncher.open({ context: { doctype: frm.doctype, name: frm.doc.name } }),
				GROUP,
			);
		}
		if (logic.showSummaryButton(boot, frm.doctype, frm.is_new())) {
			frm.add_custom_button(__("Suggest next steps"), () => startNextSteps(frm), GROUP);
		}
		decorateGroup(frm);
	},
});

// exactly once per page, otherwise dialogs would repeat. frappe.realtime may not exist yet when this
// bundle loads, so the listener is attached on the first use instead.
function ensureListening() {
	// realtime.on does nothing while the socket object is not there yet, so wait for it
	if (registered || !frappe.realtime || !frappe.realtime.socket) return;
	registered = true;
	frappe.realtime.on("compass_ai:summary_delta", onDelta("summary"));
	frappe.realtime.on("compass_ai:summary_done", onDone("summary"));
	frappe.realtime.on("compass_ai:next_steps_step", onNextStepsStep);
	frappe.realtime.on("compass_ai:next_steps_delta", onDelta("next_steps"));
	frappe.realtime.on("compass_ai:next_steps_done", onDone("next_steps"));
}
ensureListening();
