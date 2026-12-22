import type { SourceItem } from "./chat"

export type Schedule = "hourly" | "daily" | "weekly"

export const SCHEDULES: readonly Schedule[] = ["hourly", "daily", "weekly"]

export type RunStatus = "queued" | "running" | "waiting_approval" | "done" | "failed"

export const RUN_STATUSES: readonly RunStatus[] = ["queued", "running", "waiting_approval", "done", "failed"]

/** A run in one of these states is still being worked on by the server. */
export const WORKING: readonly RunStatus[] = ["queued", "running"]

export interface AgentRow {
	name: string
	title: string
	schedule: Schedule
	enabled: boolean
	next_run_on: string
	last_run_on: string
	/** Why the server switched the agent off; empty otherwise. */
	stopped_reason: string
	last_status: RunStatus | null
}

export interface Agent extends AgentRow {
	instructions: string
	tools: string[]
}

export interface AgentInput {
	title: string
	instructions: string
	tools: string[]
	schedule: Schedule
	enabled: boolean
}

export interface AgentTool {
	name: string
	description: string
	/** False: the tool only proposes a change that a person has to approve. */
	read_only: boolean
}

export interface RunRow {
	name: string
	status: RunStatus
	error: string
	steps: number
	tokens_in: number
	tokens_out: number
	creation: string
	finished_on: string
}

export interface RunAction {
	name: string
	tool: string
	status: string
	reference_doctype: string
	reference_name: string
}

export interface Run extends RunRow {
	result: string
	tool_log: { name: string; summary: string; status: string }[]
	/** What the result cites as [n]; a source the user may no longer read has only its number. */
	sources: SourceItem[]
	actions: RunAction[]
}
