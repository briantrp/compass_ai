import { callMethod, type ApiResult } from "./client"
import { getDoc } from "./settings"
import {
	isObj,
	parseDoc,
	type SettingsDoc,
	type AppInfo,
	type AuditFilters,
	type AuditEventRow,
	type Page,
	type OpsData,
	type Period,
	type ReindexStatus,
	type TestResult,
	type ToolInfo,
} from "@/types/admin"

const BASE = "compass_ai.api.admin"

export function testProvider(provider: string): Promise<ApiResult<TestResult>> {
	return callMethod(`${BASE}.test_provider`, { provider }, {
		http: "POST",
		parse: (raw) => (isObj(raw) && typeof raw.ok === "boolean" ? (raw as unknown as TestResult) : null),
	})
}

export function approvePrivateAddress(
	provider: string,
	address: string,
): Promise<ApiResult<{ provider: string; approved: boolean; address: string }>> {
	type R = { provider: string; approved: boolean; address: string }
	return callMethod<R>(`${BASE}.approve_private_address`, { provider, address, approve: true }, {
		http: "POST",
		parse: (raw) => (isObj(raw) && typeof raw.approved === "boolean" ? (raw as unknown as R) : null),
	})
}

/** No server method for this: the state lives on the single `Compass Settings` document. */
export async function getReindexStatus(): Promise<ApiResult<ReindexStatus>> {
	const result = await getDoc("Compass Settings", "Compass Settings", parseDoc<SettingsDoc>("Compass Settings"))
	if (!result.ok) return result
	return { ok: true, data: { rag_state: result.data.rag_state, index_signature: result.data.index_signature } }
}

export function reindex(args: { signature: string }): Promise<ApiResult<{ ok: true }>> {
	return callMethod<{ ok: true }>(`${BASE}.confirm_reindex`, { signature: args.signature }, {
		http: "POST",
		parse: (raw) => (isObj(raw) && raw.ok === true ? { ok: true } : null),
	})
}

const DAYS: Record<Period, number> = { today: 1, "7d": 7, "30d": 30 }

export function getOpsOverview(period: Period): Promise<ApiResult<OpsData>> {
	return callMethod(`${BASE}.ops_overview`, { days: DAYS[period] }, {
		http: "GET",
		parse: (raw) => (isObj(raw) && Array.isArray(raw.providers) && Array.isArray(raw.usage) ? (raw as unknown as OpsData) : null),
	})
}

export function listApps(): Promise<ApiResult<AppInfo[]>> {
	return callMethod(`${BASE}.list_apps`, {}, {
		http: "GET",
		parse: (raw) => (isObj(raw) && Array.isArray(raw.items) ? (raw.items as AppInfo[]) : null),
	})
}

export function listToolsSkills(): Promise<ApiResult<ToolInfo[]>> {
	return callMethod(`${BASE}.list_tools_skills`, {}, {
		http: "GET",
		parse: (raw) => (isObj(raw) && Array.isArray(raw.items) ? (raw.items as ToolInfo[]) : null),
	})
}

export function listAuditEvents(filters: AuditFilters, start: number): Promise<ApiResult<Page<AuditEventRow>>> {
	return callMethod(`${BASE}.list_audit_events`, { ...filters, start }, {
		http: "GET",
		parse: (raw) =>
			isObj(raw) && Array.isArray(raw.items)
				? { items: raw.items as AuditEventRow[], hasMore: raw.has_more === true }
				: null,
	})
}
