import { ACTION_STATUSES, type ActionChange, type ActionItem, type ActionPayload, type ActionStatus } from "@/types/actions"
import { callMethod, type ApiResult } from "./client"

const BASE = "compass_ai.api.actions"

type Obj = Record<string, unknown>
const isObj = (value: unknown): value is Obj => typeof value === "object" && value !== null && !Array.isArray(value)
const str = (value: unknown): string => (typeof value === "string" ? value : "")

function parseChange(raw: unknown): ActionChange | null {
	if (!isObj(raw) || typeof raw.fieldname !== "string") return null
	const change: ActionChange = { fieldname: raw.fieldname, label: str(raw.label), old: raw.old, new: raw.new }
	if (typeof raw.fieldtype === "string" && raw.fieldtype) change.fieldtype = raw.fieldtype
	if (change.fieldtype !== "Table") return change
	// rows nobody can read in full must not be approved
	if (!Array.isArray(raw.new) || !raw.new.every(isObj) || !Array.isArray(raw.columns)) return null
	change.columns = raw.columns.filter(isObj).map((c) => ({ fieldname: str(c.fieldname), label: str(c.label), fieldtype: str(c.fieldtype) }))
	return change
}

/** A half-readable action must not be approvable: one bad change rejects the whole entry. */
export function parseAction(raw: unknown): ActionItem | null {
	if (!isObj(raw) || typeof raw.name !== "string" || typeof raw.tool !== "string") return null
	if (!ACTION_STATUSES.includes(raw.status as ActionStatus) || !Array.isArray(raw.changes)) return null
	const changes: ActionChange[] = []
	for (const entry of raw.changes) {
		const change = parseChange(entry)
		if (!change) return null
		changes.push(change)
	}
	return {
		name: raw.name,
		tool: raw.tool,
		status: raw.status as ActionStatus,
		reference_doctype: str(raw.reference_doctype),
		reference_name: str(raw.reference_name),
		changes,
		text: str(raw.text),
		error: str(raw.error),
		created: str(raw.created),
		expires_on: str(raw.expires_on),
		message: str(raw.message),
		agent_run: str(raw.agent_run),
	}
}

function parseList(raw: unknown): ActionItem[] | null {
	if (!Array.isArray(raw)) return null
	const out: ActionItem[] = []
	for (const entry of raw) {
		const action = parseAction(entry)
		if (!action) return null
		out.push(action)
	}
	return out
}

export function listActions(filter: {
	conversation?: string
	agentRun?: string
	status?: ActionStatus
}): Promise<ApiResult<ActionItem[]>> {
	const args: Obj = {}
	if (filter.conversation) args.conversation = filter.conversation
	if (filter.agentRun) args.agent_run = filter.agentRun
	if (filter.status) args.status = filter.status
	return callMethod(`${BASE}.list_actions`, args, { http: "GET", parse: parseList })
}

export function getAction(name: string): Promise<ApiResult<ActionItem>> {
	return callMethod(`${BASE}.get_action`, { name }, { http: "GET", parse: parseAction })
}

export function approveAction(name: string, payload?: ActionPayload): Promise<ApiResult<ActionItem>> {
	const args: Obj = payload ? { name, payload: JSON.stringify(payload) } : { name }
	return callMethod(`${BASE}.approve`, args, { http: "POST", parse: parseAction })
}

export function rejectAction(name: string): Promise<ApiResult<ActionItem>> {
	return callMethod(`${BASE}.reject`, { name }, { http: "POST", parse: parseAction })
}
