import { beforeEach, describe, expect, it, vi } from "vitest"
import { flushPromises } from "@vue/test-utils"
import ProviderForm from "@/views/settings/ProviderForm.vue"
import { fail, mountAt, ok } from "./admin-helpers"
import type { ProviderDoc } from "@/types/admin"

vi.mock("@/api/settings", () => ({ getDoc: vi.fn(), saveDoc: vi.fn(), insertDoc: vi.fn() }))
vi.mock("@/api/admin", () => ({ testProvider: vi.fn(), approvePrivateAddress: vi.fn() }))
import { getDoc, insertDoc, saveDoc } from "@/api/settings"

const stored = (patch: Partial<ProviderDoc> = {}): ProviderDoc => ({
	doctype: "Compass Provider",
	name: "main",
	modified: "2026-12-18 10:00:00",
	provider_name: "main",
	kind: "chat",
	base_url: "https://api.example.com/v1",
	model: "m1",
	api_key: "*****",
	price_in_per_1m: 0,
	price_out_per_1m: 0,
	allow_private_address: 0,
	approved_address: "",
	last_test_ok: 0,
	last_test_at: null,
	last_test_error_kind: "",
	embedding_dimension: 0,
	...patch,
})

beforeEach(() => vi.resetAllMocks())

async function openExisting() {
	vi.mocked(getDoc).mockResolvedValue(ok(stored()) as never)
	return mountAt(ProviderForm, "/settings/providers/main", "/settings/providers/:name")
}

describe("ProviderForm", () => {
	it("sends the placeholder back when the key was not touched", async () => {
		const w = await openExisting()
		const model = w.find("input[type=text][value=m1], input[value=m1]")
		await model.setValue("m2")
		vi.mocked(saveDoc).mockResolvedValue(ok(stored({ model: "m2" })) as never)
		await w.find("form").trigger("submit")
		await flushPromises()
		const sent = vi.mocked(saveDoc).mock.calls[0]![0] as ProviderDoc
		expect(sent.api_key).toBe("*****")
		expect(sent.model).toBe("m2")
	})

	it("sends a new key once and never leaves it in the DOM after saving", async () => {
		const w = await openExisting()
		await w.find("input[type=password]").setValue("sk-secret-value")
		vi.mocked(saveDoc).mockResolvedValue(ok(stored()) as never)
		await w.find("form").trigger("submit")
		await flushPromises()
		expect((vi.mocked(saveDoc).mock.calls[0]![0] as ProviderDoc).api_key).toBe("sk-secret-value")
		expect(document.body.innerHTML).not.toContain("sk-secret-value")
		expect((w.find("input[type=password]").element as HTMLInputElement).value).toBe("")
	})

	it("omits api_key for a new provider without input", async () => {
		const w = await mountAt(ProviderForm, "/settings/providers/new", "/settings/providers/:name")
		const inputs = w.findAll("input")
		await inputs[0]!.setValue("fresh")
		vi.mocked(insertDoc).mockResolvedValue(ok(stored({ name: "fresh" })) as never)
		await w.find("form").trigger("submit")
		await flushPromises()
		const sent = vi.mocked(insertDoc).mock.calls[0]![0] as Record<string, unknown>
		expect("api_key" in sent).toBe(false)
	})

	it("shows the data-flow sentence and the key text", async () => {
		const w = await openExisting()
		expect(w.text()).toContain("The following data goes to this provider: messages, documents.")
		expect(w.text()).toContain("never shown again")
	})

	it("shows an error when saving fails", async () => {
		const w = await openExisting()
		await w.find("input[type=password]").setValue("x")
		vi.mocked(saveDoc).mockResolvedValue(fail(417, "No") as never)
		await w.find("form").trigger("submit")
		await flushPromises()
		expect(w.find("[role=alert]").text()).toContain("No")
	})
})
