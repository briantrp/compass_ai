import { beforeEach, describe, expect, it, vi } from "vitest"
import { flushPromises } from "@vue/test-utils"
import ProviderForm from "@/views/settings/ProviderForm.vue"
import { mountAt, ok } from "./admin-helpers"
import type { TestErrorKind } from "@/types/admin"

vi.mock("@/api/settings", () => ({ getDoc: vi.fn(), saveDoc: vi.fn(), insertDoc: vi.fn() }))
vi.mock("@/api/admin", () => ({ testProvider: vi.fn(), approvePrivateAddress: vi.fn() }))
import { testProvider } from "@/api/admin"
import { getDoc } from "@/api/settings"

const doc = {
	doctype: "Compass Provider", name: "main", modified: "t", provider_name: "main", kind: "chat",
	base_url: "https://api.example.com", model: "m", api_key: "*****", price_in_per_1m: 0, price_out_per_1m: 0,
	allow_private_address: 0, approved_address: "", last_test_ok: 0, last_test_at: null,
	last_test_error_kind: "", embedding_dimension: 0,
}
beforeEach(() => vi.resetAllMocks())

const TEXTS: Record<TestErrorKind, string> = {
	address_not_allowed: "The address is not allowed.",
	dns: "The host name could not be resolved.",
	timeout: "The provider did not answer in time.",
	auth: "The provider rejected the key.",
	http_4xx: "The provider refused the request",
	http_5xx: "The provider reported an error",
	bad_response: "The answer was not in the expected format.",
	too_large: "The answer was larger than allowed.",
}

describe("provider test button", () => {
	it.each(Object.entries(TEXTS))("shows the text for %s and never the key", async (kind, text) => {
		vi.mocked(getDoc).mockResolvedValue(ok(doc) as never)
		vi.mocked(testProvider).mockResolvedValue(
			ok({ ok: false, error_kind: kind as TestErrorKind, latency_ms: 5, dimension: null, needs_reindex: false }) as never,
		)
		const w = await mountAt(ProviderForm, "/settings/providers/main", "/settings/providers/:name")
		await w.find("[data-test=test]").trigger("click")
		await flushPromises()
		expect(w.find("[data-test=test-error]").text()).toContain(text)
		expect(document.body.innerHTML).not.toContain("sk-")
	})

	it("is blocked while there are unsaved changes", async () => {
		vi.mocked(getDoc).mockResolvedValue(ok(doc) as never)
		const w = await mountAt(ProviderForm, "/settings/providers/main", "/settings/providers/:name")
		expect(w.find("[data-test=test]").attributes("disabled")).toBeUndefined()
		await w.find("input[type=password]").setValue("abc")
		expect(w.find("[data-test=test]").attributes("disabled")).toBeDefined()
		expect(w.text()).toContain("Save first, the test uses the saved settings.")
	})

	it("offers the approval for address_not_allowed", async () => {
		vi.mocked(getDoc).mockResolvedValue(ok(doc) as never)
		vi.mocked(testProvider).mockResolvedValue(
			ok({ ok: false, error_kind: "address_not_allowed", latency_ms: 0, dimension: null, needs_reindex: false }) as never,
		)
		const w = await mountAt(ProviderForm, "/settings/providers/main", "/settings/providers/:name")
		await w.find("[data-test=test]").trigger("click")
		await flushPromises()
		expect(w.find("[data-test=open-approval]").exists()).toBe(true)
	})
})
