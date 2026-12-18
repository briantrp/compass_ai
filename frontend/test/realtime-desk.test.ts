import { afterEach, describe, expect, it, vi } from "vitest"

vi.mock("socket.io-client", () => ({ io: vi.fn() }))

import { io } from "socket.io-client"
import { connectRealtime } from "@/api/realtime"

const transport = { csrf_token: "t", site_name: "s", socketio_port: null, lang: "en" }

afterEach(() => {
	delete window.frappe
	vi.clearAllMocks()
})

describe("desk realtime", () => {
	it("uses frappe.realtime and opens no second socket", () => {
		const on = vi.fn()
		const off = vi.fn()
		window.frappe = { realtime: { on, off } }
		const conn = connectRealtime(transport)
		const handler = vi.fn()
		const stop = conn.subscribe("compass_chat", handler)
		expect(on).toHaveBeenCalledWith("compass_chat", handler)
		stop()
		expect(off).toHaveBeenCalledWith("compass_chat", handler)
		conn.subscribe("compass_chat", handler)
		conn.close()
		expect(off).toHaveBeenCalledTimes(2)
		expect(io).not.toHaveBeenCalled()
	})
})
