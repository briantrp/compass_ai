import { callMethod, type ApiResult } from "./client"
import { deleteDoc, listDocs } from "./settings"
import { isObj, type Page } from "@/types/admin"

export const RESTRICTION = "Compass Restriction"

export type RestrictionType = "Tool" | "Write" | "Field"

export interface Restriction {
	name: string
	role: string
	restriction_type: RestrictionType
	tool: string | null
	document_type: string | null
	fieldname: string | null
}

export type NewRestriction = Omit<Restriction, "name">

const parse = (raw: unknown): Restriction | null =>
	isObj(raw) && typeof raw.name === "string" && typeof raw.role === "string" ? (raw as unknown as Restriction) : null

export function listRestrictions(start: number, pageLength: number): Promise<ApiResult<Page<Restriction>>> {
	const fields = ["name", "role", "restriction_type", "tool", "document_type", "fieldname"]
	return listDocs(RESTRICTION, { fields, start, pageLength }, parse)
}

export function addRestriction(rule: NewRestriction): Promise<ApiResult<Restriction>> {
	const doc = { doctype: RESTRICTION, ...rule }
	return callMethod("frappe.client.insert", { doc }, { http: "POST", parse })
}

export function removeRestriction(name: string): Promise<ApiResult<null>> {
	return deleteDoc(RESTRICTION, name)
}

export function listRoles(): Promise<ApiResult<string[]>> {
	return callMethod("compass_ai.api.restrictions.list_roles", {}, {
		http: "GET",
		parse: (raw) => (isObj(raw) && Array.isArray(raw.items) ? (raw.items as string[]) : null),
	})
}
