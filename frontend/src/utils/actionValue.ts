import type { ActionChange, ActionItem, ActionPayload } from "@/types/actions"

/** A field value as plain text; an empty string means there is no value. */
export function displayValue(value: unknown): string {
	if (value === null || value === undefined) return ""
	return typeof value === "object" ? JSON.stringify(value, null, 2) : String(value)
}

export type InputKind = "textarea" | "text" | "checkbox" | "number" | "date" | "datetime-local" | "time"

const NUMBER_TYPES = new Set(["Int", "Long Int", "Float", "Currency", "Percent", "Rating", "Duration"])
const SHORT_TYPES = new Set(["Data", "Link", "Dynamic Link", "Select"])
const DATE = /^\d{4}-\d{2}-\d{2}$/
const TIME = /^\d{2}:\d{2}(:\d{2}(\.\d{1,3})?)?$/
const DATETIME = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,3})?)?$/

/** The proposed value in the form its input understands. */
function draftValue(change: ActionChange): string {
	const text = displayValue(change.new)
	// Frappe writes a space and microseconds, the browser wants a T and at most milliseconds
	if (change.fieldtype === "Datetime") return text.replace(" ", "T").replace(/(\.\d{3})\d+$/, "$1")
	if (change.fieldtype === "Time") return text.replace(/(\.\d{3})\d+$/, "$1")
	return text
}

/** A typed input shows a value it cannot read as empty, so such a value (or an unknown type) gets a plain text field. */
export function inputKind(change: ActionChange): InputKind {
	const { fieldtype } = change
	const text = draftValue(change)
	const fits = (pattern: RegExp) => text === "" || pattern.test(text)
	if (fieldtype === "Check" && ["", "0", "1"].includes(text)) return "checkbox"
	if (fieldtype && NUMBER_TYPES.has(fieldtype) && (text === "" || typeof change.new === "number")) return "number"
	if (fieldtype === "Date" && fits(DATE)) return "date"
	if (fieldtype === "Datetime" && fits(DATETIME)) return "datetime-local"
	if (fieldtype === "Time" && fits(TIME)) return "time"
	if (fieldtype && SHORT_TYPES.has(fieldtype) && !/[\r\n]/.test(text)) return "text"
	return "textarea"
}

export interface ActionDraft {
	text: string
	values: Record<string, string>
}

export function draftOf(action: ActionItem): ActionDraft {
	return {
		text: action.text,
		values: Object.fromEntries(action.changes.map((c) => [c.fieldname, draftValue(c)])),
	}
}

/** The server wants numbers for number fields; anything else stays text and the server judges it. */
function typed(value: string, change: ActionChange): unknown {
	const kind = inputKind(change)
	if (kind === "datetime-local") return value.replace("T", " ")
	const numeric = kind === "number" || kind === "checkbox" || typeof change.new === "number"
	if (!numeric || value.trim() === "") return value
	const number = Number(value)
	return Number.isFinite(number) ? number : value
}

/** What to send with the approval: undefined when the user changed nothing. */
export function editedPayload(action: ActionItem, draft: ActionDraft): ActionPayload | undefined {
	const before = draftOf(action)
	if (action.tool === "add_comment") return draft.text === before.text ? undefined : { text: draft.text }
	if (action.changes.every((c) => draft.values[c.fieldname] === before.values[c.fieldname])) return undefined
	const values = Object.fromEntries(
		action.changes.map((c) => {
			const value = draft.values[c.fieldname] ?? ""
			return [c.fieldname, value === before.values[c.fieldname] ? c.new : typed(value, c)]
		}),
	)
	return action.tool === "create_draft" ? { values } : { changes: values }
}
