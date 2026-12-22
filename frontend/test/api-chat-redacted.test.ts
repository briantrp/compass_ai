import { beforeEach, expect, it, vi } from "vitest"

vi.mock("@/api/client", () => ({ callMethod: vi.fn() }))
import { sendMessage } from "@/api/chat"
import { callMethod } from "@/api/client"

const raw = { conversation: "c1", user_message: "u1", assistant_message: "a1", job_id: "j", context_status: "none" }

beforeEach(() => {
	vi.mocked(callMethod).mockReset()
})

it.each([
	[["iban", "payment_card"], ["iban", "payment_card"]],
	[undefined, undefined],
])("send_message passes on the redacted kinds %j", async (redacted, expected) => {
	vi.mocked(callMethod).mockImplementation(async (_method, _args, options) => {
		const data = options.parse({ ...raw, redacted })
		if (data === null) throw new Error("the answer did not parse")
		return { ok: true, data }
	})
	const result = await sendMessage({ conversation: null, text: "x" })
	expect(result.ok && result.data.redacted).toEqual(expected)
})
