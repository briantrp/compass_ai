import { isObj, type Page } from "@/types/admin"
import {
	RUN_STATUSES,
	SCHEDULES,
	type Agent,
	type AgentInput,
	type AgentRow,
	type AgentTool,
	type Run,
	type RunRow,
	type RunStatus,
	type Schedule,
} from "@/types/agents"
import { parseSource } from "./chat"
import { callMethod, type ApiResult } from "./client"

const BASE = "compass_ai.api.agents"

type Obj = Record<string, unknown>
const str = (value: unknown): string => (typeof value === "string" ? value : "")
const num = (value: unknown): number => (typeof value === "number" ? value : 0)
const isStatus = (value: unknown): value is RunStatus => RUN_STATUSES.includes(value as RunStatus)

function parseAgentRow(raw: unknown): AgentRow | null {
	if (!isObj(raw) || typeof raw.name !== "string" || typeof raw.title !== "string") return null
	if (!SCHEDULES.includes(raw.schedule as Schedule)) return null
	return {
		name: raw.name,
		title: raw.title,
		schedule: raw.schedule as Schedule,
		enabled: Boolean(raw.enabled),
		next_run_on: str(raw.next_run_on),
		last_run_on: str(raw.last_run_on),
		stopped_reason: str(raw.stopped_reason),
		last_status: isStatus(raw.last_status) ? raw.last_status : null,
	}
}

export function parseAgent(raw: unknown): Agent | null {
	const row = parseAgentRow(raw)
	if (!row || !isObj(raw) || typeof raw.instructions !== "string" || !Array.isArray(raw.tools)) return null
	return { ...row, instructions: raw.instructions, tools: raw.tools.filter((t): t is string => typeof t === "string") }
}

function parseRunRow(raw: unknown): RunRow | null {
	if (!isObj(raw) || typeof raw.name !== "string" || !isStatus(raw.status)) return null
	return {
		name: raw.name,
		status: raw.status,
		error: str(raw.error),
		steps: num(raw.steps),
		tokens_in: num(raw.tokens_in),
		tokens_out: num(raw.tokens_out),
		creation: str(raw.creation),
		finished_on: str(raw.finished_on),
	}
}

const objects = (value: unknown): Obj[] => (Array.isArray(value) ? value.filter(isObj) : [])

export function parseRun(raw: unknown): Run | null {
	const row = parseRunRow(raw)
	if (!row || !isObj(raw) || !Array.isArray(raw.actions)) return null
	return {
		...row,
		result: str(raw.result),
		tool_log: objects(raw.tool_log).map((t) => ({ name: str(t.name), summary: str(t.summary), status: str(t.status) })),
		// a broken entry is dropped, it must not hide the result
		sources: objects(raw.sources).flatMap((s) => parseSource(s) ?? []),
		actions: objects(raw.actions).map((a) => ({
			name: str(a.name),
			tool: str(a.tool),
			status: str(a.status),
			reference_doctype: str(a.reference_doctype),
			reference_name: str(a.reference_name),
		})),
	}
}

function parsePage<T>(item: (raw: unknown) => T | null) {
	return (raw: unknown): Page<T> | null => {
		if (!isObj(raw) || !Array.isArray(raw.items) || typeof raw.has_more !== "boolean") return null
		const items = raw.items.map(item)
		if (items.some((i) => i === null)) return null
		return { items: items as T[], hasMore: raw.has_more }
	}
}

export function listAgents(start = 0): Promise<ApiResult<Page<AgentRow>>> {
	return callMethod(`${BASE}.list_agents`, { start }, { http: "GET", parse: parsePage(parseAgentRow) })
}

export function getAgent(name: string): Promise<ApiResult<Agent>> {
	return callMethod(`${BASE}.get_agent`, { name }, { http: "GET", parse: parseAgent })
}

/** Without a name the server creates the agent. */
export function saveAgent(name: string | null, input: AgentInput): Promise<ApiResult<Agent>> {
	const args = { ...input, tools: JSON.stringify(input.tools), enabled: input.enabled ? 1 : 0 }
	return callMethod(`${BASE}.save`, name ? { name, ...args } : args, { http: "POST", parse: parseAgent })
}

export function deleteAgent(name: string): Promise<ApiResult<true>> {
	return callMethod<true>(`${BASE}.delete_agent`, { name }, {
		http: "POST",
		parse: (raw) => (isObj(raw) && raw.deleted === true ? true : null),
	})
}

export function runAgent(name: string): Promise<ApiResult<{ run: string }>> {
	return callMethod(`${BASE}.run_now`, { name }, {
		http: "POST",
		parse: (raw) => (isObj(raw) && typeof raw.run === "string" ? { run: raw.run } : null),
	})
}

export function listRuns(agent: string, start = 0): Promise<ApiResult<Page<RunRow>>> {
	return callMethod(`${BASE}.list_runs`, { agent, start }, { http: "GET", parse: parsePage(parseRunRow) })
}

export function getRun(name: string): Promise<ApiResult<Run>> {
	return callMethod(`${BASE}.get_run`, { name }, { http: "GET", parse: parseRun })
}

export function listAgentTools(): Promise<ApiResult<AgentTool[]>> {
	return callMethod(`${BASE}.list_tools`, {}, {
		http: "GET",
		parse: (raw) => {
			if (!isObj(raw) || !Array.isArray(raw.items)) return null
			return objects(raw.items).flatMap((t) =>
				typeof t.name === "string"
					? [{ name: t.name, description: str(t.description), read_only: t.read_only !== false }]
					: [],
			)
		},
	})
}
