import { describe, expect, it } from "vitest"
import { parseBootData, parseTransport, readBoot } from "@/boot"

import { validBoot } from "./fixtures"
const transport = { csrf_token: "t", site_name: "s", socketio_port: null, lang: "en" }

describe("readBoot", () => {
	it("accepts valid boot data", () => {
		const result = readBoot({ boot: validBoot, transport })
		expect(result.status).toBe("ready")
	})
	it("ignores unknown extra fields", () => {
		expect(parseBootData({ ...validBoot, extra: 1 })?.can_chat).toBe(true)
	})
	it("reads the write switch; without it the server decides on approval", () => {
		expect(parseBootData({ ...validBoot, writes_enabled: false })?.writes_enabled).toBe(false)
		const rest: Record<string, unknown> = { ...validBoot }
		delete rest.writes_enabled
		expect(parseBootData(rest)?.writes_enabled).toBe(true)
	})
	it("fails on a missing field", () => {
		const rest: Record<string, unknown> = { ...validBoot }
		delete rest.rag
		expect(parseBootData(rest)).toBeNull()
		expect(readBoot({ boot: rest, transport }).status).toBe("failed")
	})
	it("fails on a wrong type or unknown state", () => {
		expect(parseBootData({ ...validBoot, can_chat: "yes" })).toBeNull()
		expect(parseBootData({ ...validBoot, ai_state: "weird" })).toBeNull()
		expect(parseBootData({ ...validBoot, access: { user: true } })).toBeNull()
		expect(parseBootData({ ...validBoot, provider: { label: 1 } })).toBeNull()
		expect(parseBootData({ ...validBoot, limit: { used: 1 } })).toBeNull()
		expect(parseBootData({ ...validBoot, data_kinds: [1] })).toBeNull()
	})
	it("accepts a limit and keeps transport on failure", () => {
		const limit = { used: 1, max: 2, resets_at: "x" }
		expect(parseBootData({ ...validBoot, limit })?.limit).toEqual(limit)
		const failed = readBoot({ boot: null, transport })
		expect(failed).toEqual({ status: "failed", transport: { ...transport } })
	})
	it("fails on non-objects", () => {
		expect(readBoot(null)).toEqual({ status: "failed", transport: null })
		expect(parseTransport({ csrf_token: 1 })).toBeNull()
		expect(parseTransport({ csrf_token: "a", site_name: "b", lang: "en", socketio_port: "x" })).toBeNull()
	})
})
