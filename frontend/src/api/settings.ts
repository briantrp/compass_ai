import { callMethod, type ApiResult } from "./client"
import { isObj, type FieldInfo, type Page } from "@/types/admin"
import { toApiError } from "./errors"
import { frappeRequest } from "frappe-ui"

type Parse<T> = (raw: unknown) => T | null

export function getDoc<T>(doctype: string, name: string, parse: Parse<T>): Promise<ApiResult<T>> {
	return callMethod("frappe.client.get", { doctype, name }, { http: "GET", parse })
}

/** `frappe.client.save` needs the whole document incl. `modified` for the timestamp check. */
export function saveDoc<T extends { doctype: string; name: string; modified: string }>(
	doc: T,
	parse: Parse<T>,
): Promise<ApiResult<T>> {
	return callMethod("frappe.client.save", { doc }, { http: "POST", parse })
}

export function insertDoc<T extends { doctype: string }>(doc: T, parse: Parse<T>): Promise<ApiResult<T>> {
	return callMethod("frappe.client.insert", { doc }, { http: "POST", parse })
}

export async function deleteDoc(doctype: string, name: string): Promise<ApiResult<null>> {
	const result = await callMethod("frappe.client.delete", { doctype, name }, { http: "POST", parse: () => true })
	return result.ok ? { ok: true, data: null } : result
}

export interface ListOptions {
	fields: string[]
	filters?: Record<string, unknown>
	start: number
	pageLength: number
}

/** Fetches one row more than asked for, so `hasMore` needs no count query. */
export async function listDocs<T>(
	doctype: string,
	options: ListOptions,
	parse: Parse<T>,
): Promise<ApiResult<Page<T>>> {
	const args = {
		doctype,
		fields: JSON.stringify(options.fields),
		filters: JSON.stringify(options.filters ?? {}),
		order_by: "modified desc",
		limit_start: options.start,
		limit_page_length: options.pageLength + 1,
	}
	return callMethod("frappe.client.get_list", args, {
		http: "GET",
		parse: (raw) => {
			if (!Array.isArray(raw)) return null
			const rows = raw.map(parse)
			if (rows.some((r) => r === null)) return null
			const items = (rows as T[]).slice(0, options.pageLength)
			return { items, hasMore: rows.length > options.pageLength }
		},
	})
}

export function searchDoctypes(txt: string): Promise<ApiResult<string[]>> {
	return callMethod(
		"frappe.desk.search.search_link",
		{ doctype: "DocType", txt, page_length: 10 },
		{
			http: "GET",
			parse: (raw) => {
				if (!Array.isArray(raw)) return null
				return raw.flatMap((r) => (isObj(r) && typeof r.value === "string" ? [r.value] : []))
			},
		},
	)
}

/** `null` means "the server refused (no read right)": the caller falls back to free input. */
export async function getDoctypeFields(doctype: string): Promise<ApiResult<FieldInfo[]> | null> {
	try {
		const raw: unknown = await frappeRequest({
			url: "/api/method/frappe.desk.form.load.getdoctype",
			method: "GET",
			params: { doctype },
		})
		const docs = isObj(raw) ? raw.docs : null
		const first: unknown = Array.isArray(docs) ? docs[0] : null
		if (!isObj(first) || !Array.isArray(first.fields)) {
			return { ok: false, error: { code: "unknown", message: "", status: 200 } }
		}
		const fields = first.fields.flatMap((f: unknown): FieldInfo[] =>
			isObj(f) && typeof f.fieldname === "string"
				? [{ fieldname: f.fieldname, label: String(f.label ?? f.fieldname), fieldtype: String(f.fieldtype ?? "") }]
				: [],
		)
		return { ok: true, data: fields }
	} catch (caught) {
		const error = toApiError(caught)
		if (error.code === "permission") return null
		return { ok: false, error }
	}
}
