import { beforeEach, describe, expect, it, vi } from "vitest"

let reply: (options: unknown) => Promise<unknown> = async () => undefined
const seen: unknown[] = []
vi.mock("frappe-ui", () => ({
	frappeRequest: (options: unknown) => {
		seen.push(options)
		return reply(options)
	},
}))

import { callMethod, setSessionExpiredHandler } from "@/api/client"
import { toApiError } from "@/api/errors"

const parse = (raw: unknown) => (typeof raw === "string" ? raw : null)

beforeEach(() => {
	seen.length = 0
})

describe("callMethod", () => {
	it("sends GET params and POST params with the verb", async () => {
		reply = async () => "ok"
		await callMethod("a.b", { x: 1 }, { http: "GET", parse })
		expect(seen.at(-1)).toEqual({ url: "/api/method/a.b", method: "GET", params: { x: 1 } })
		await callMethod("a.b", { y: 2 }, { http: "POST", parse })
		expect(seen.at(-1)).toEqual({ url: "/api/method/a.b", method: "POST", params: { y: 2 } })
	})
	it("returns data, and unknown when parse rejects the shape", async () => {
		reply = async () => "ok"
		expect(await callMethod("m", {}, { http: "GET", parse })).toEqual({ ok: true, data: "ok" })
		reply = async () => 5
		const bad = await callMethod("m", {}, { http: "GET", parse })
		expect(bad.ok).toBe(false)
		if (!bad.ok) expect(bad.error.code).toBe("unknown")
	})
	it("maps errors and calls the session handler", async () => {
		let calls = 0
		setSessionExpiredHandler(() => {
			calls += 1
		})
		reply = async () => {
			throw Object.assign(new Error("x"), { status: 401, messages: [] })
		}
		const result = await callMethod("m", {}, { http: "GET", parse })
		expect(result.ok).toBe(false)
		expect(calls).toBe(1)
	})
})

describe("toApiError", () => {
	it("maps 403 to permission and csrf 403 to session_expired", () => {
		expect(toApiError({ status: 403, messages: ["Nope"] }).code).toBe("permission")
		expect(toApiError({ status: 403, messages: ["Invalid CSRF token"] }).code).toBe("session_expired")
	})
	it("reads short codes from 417", () => {
		const error = toApiError({ status: 417, messages: ["limit_reached: Daily limit used"] })
		expect(error.code).toBe("limit_reached")
		expect(error.message).toBe("Daily limit used")
		expect(toApiError({ status: 417, messages: ["something else"] }).code).toBe("unknown")
	})
	it("maps network failures and strips markup", () => {
		expect(toApiError(new TypeError("Failed to fetch")).code).toBe("network")
		expect(toApiError({ status: 500, messages: ["<b>Boom</b>"] }).message).toBe("Boom")
		expect(toApiError({ response: { status: 403 }, message: "x" }).code).toBe("permission")
		expect(toApiError("str").code).toBe("unknown")
	})
})
