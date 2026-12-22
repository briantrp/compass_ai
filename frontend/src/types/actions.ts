export type ActionStatus = "pending" | "approved" | "rejected" | "executed" | "failed" | "expired"

export const ACTION_STATUSES: readonly ActionStatus[] = [
	"pending",
	"approved",
	"rejected",
	"executed",
	"failed",
	"expired",
]

export interface ActionColumn {
	fieldname: string
	label: string
	fieldtype: string
}

export interface ActionChange {
	fieldname: string
	label: string
	old: unknown
	new: unknown
	/** Frappe field type; older servers do not send it. */
	fieldtype?: string
	/** Only for a table: `new` then holds one object per row. */
	columns?: ActionColumn[]
}

/** A change Kai or an agent proposed. Nothing is written before the owner approves it. */
export interface ActionItem {
	name: string
	tool: string
	status: ActionStatus
	reference_doctype: string
	/** Empty for a draft that is not created yet. */
	reference_name: string
	changes: ActionChange[]
	/** Free text the tool will write (a comment). */
	text: string
	error: string
	created: string
	expires_on: string
	/** The chat message that proposed it; empty for agent runs. */
	message: string
	agent_run: string
}

/** Edited values, one key per tool: add_comment, update_document, create_draft. */
export type ActionPayload =
	| { text: string }
	| { changes: Record<string, unknown> }
	| { values: Record<string, unknown> }
