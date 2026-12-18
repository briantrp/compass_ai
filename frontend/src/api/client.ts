import { frappeRequest } from "frappe-ui"
import { toApiError, type ApiError } from "./errors"

export type ApiResult<T> = { ok: true; data: T } | { ok: false; error: ApiError }

interface CallOptions<T> {
	http: "GET" | "POST"
	parse: (raw: unknown) => T | null
}

let onSessionExpired: () => void = () => undefined

export function setSessionExpiredHandler(handler: () => void): void {
	onSessionExpired = handler
}

/** The only place that talks to the server (rule 19.9). `frappeRequest` honours GET, `call` does not. */
export async function callMethod<T>(
	method: string,
	args: Record<string, unknown>,
	options: CallOptions<T>,
): Promise<ApiResult<T>> {
	try {
		const raw: unknown = await frappeRequest({
			url: `/api/method/${method}`,
			method: options.http,
			// frappe-ui puts `params` into the query string for GET and into the JSON body otherwise
			params: args,
		})
		const data = options.parse(raw)
		if (data === null) return { ok: false, error: { code: "unknown", message: "", status: 200 } }
		return { ok: true, data }
	} catch (caught) {
		const error = toApiError(caught)
		if (error.code === "session_expired") onSessionExpired()
		return { ok: false, error }
	}
}
