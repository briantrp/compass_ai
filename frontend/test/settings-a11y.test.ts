import { beforeEach, describe, expect, it, vi } from "vitest"
import { flushPromises } from "@vue/test-utils"
import AppsRag from "@/views/settings/AppsRag.vue"
import FieldBlocks from "@/views/settings/FieldBlocks.vue"
import GeneralSettings from "@/views/settings/GeneralSettings.vue"
import OpsOverview from "@/views/settings/OpsOverview.vue"
import ProviderForm from "@/views/settings/ProviderForm.vue"
import ProviderList from "@/views/settings/ProviderList.vue"
import SkillForm from "@/views/settings/SkillForm.vue"
import SummaryDoctypes from "@/views/settings/SummaryDoctypes.vue"
import ToolsSkills from "@/views/settings/ToolsSkills.vue"
import { mountAt, ok, settingsDoc } from "./admin-helpers"

vi.mock("@/api/settings", () => ({
	getDoc: vi.fn(), saveDoc: vi.fn(), insertDoc: vi.fn(), listDocs: vi.fn(), searchDoctypes: vi.fn(), getDoctypeFields: vi.fn(),
}))
vi.mock("@/api/admin", () => ({
	listApps: vi.fn(), getOpsOverview: vi.fn(), listToolsSkills: vi.fn(), testProvider: vi.fn(), reindex: vi.fn(),
}))
import { getOpsOverview, listApps, listToolsSkills } from "@/api/admin"
import { getDoc, listDocs, searchDoctypes } from "@/api/settings"

const provider = {
	doctype: "Compass Provider", name: "main", modified: "t", provider_name: "main", kind: "chat", base_url: "https://x.example",
	model: "m", api_key: "*****", price_in_per_1m: 0, price_out_per_1m: 0, allow_private_address: 0, approved_address: "",
	last_test_ok: 0, last_test_at: null, last_test_error_kind: "", embedding_dimension: 0,
}

beforeEach(() => {
	vi.resetAllMocks()
	vi.mocked(listDocs).mockResolvedValue(ok({ items: [], hasMore: false }) as never)
	vi.mocked(searchDoctypes).mockResolvedValue(ok([]) as never)
	vi.mocked(listApps).mockResolvedValue(ok([{ app: "erpnext", title: "ERPNext", installed: true, rag_enabled: false, records_enabled: false }]) as never)
	vi.mocked(getOpsOverview).mockResolvedValue(ok({ vector_available: true, rag_state: "off", providers: [], tools: [], index: [], usage: [] }) as never)
	vi.mocked(listToolsSkills).mockResolvedValue(ok([{ key: "tool:compass:s", kind: "tool", origin: "compass", name: "s", description: "d", enabled: true, state: "ok" }]) as never)
	vi.mocked(getDoc).mockImplementation(async (doctype: string) =>
		(doctype === "Compass Provider" ? ok(provider) : doctype === "Compass Skill" ? ok({ doctype, name: "s", modified: "t", skill_name: "s", description: "d", instructions: "i", origin: "manual" }) : ok(settingsDoc())) as never,
	)
})

/** No axe package is installed, so this checks the rules that matter most here: names for controls and one h1. */
function problems(root: ParentNode): string[] {
	const found: string[] = []
	const named = (el: Element): boolean =>
		!!(el.getAttribute("aria-label") || el.getAttribute("aria-labelledby") || el.textContent?.trim() ||
			(el.id && root.querySelector(`label[for="${el.id}"]`)) || el.closest("label"))
	root.querySelectorAll("input:not([type=hidden]), select, textarea").forEach((el) => {
		if (!named(el)) found.push(`unlabelled ${el.tagName.toLowerCase()}`)
	})
	root.querySelectorAll("button, [role=switch]").forEach((el) => {
		if (!named(el)) found.push("button without a name")
	})
	if (root.querySelectorAll("h1").length !== 1) found.push("needs exactly one h1")
	return found
}

const pages: [string, unknown, string, string][] = [
	["GeneralSettings", GeneralSettings, "/settings/general", "/settings/general"],
	["ProviderList", ProviderList, "/settings/providers", "/settings/providers"],
	["ProviderForm", ProviderForm, "/settings/providers/main", "/settings/providers/:name"],
	["AppsRag", AppsRag, "/settings/apps", "/settings/apps"],
	["FieldBlocks", FieldBlocks, "/settings/field-blocks", "/settings/field-blocks"],
	["SummaryDoctypes", SummaryDoctypes, "/settings/summary", "/settings/summary"],
	["ToolsSkills", ToolsSkills, "/settings/tools", "/settings/tools"],
	["OpsOverview", OpsOverview, "/settings/ops", "/settings/ops"],
	["SkillForm", SkillForm, "/settings/skills/s", "/settings/skills/:name"],
]

describe("settings accessibility", () => {
	it.each(pages)("%s: labelled controls and one h1", async (_n, component, path, route) => {
		document.body.innerHTML = ""
		const w = await mountAt(component as never, path, route)
		await flushPromises()
		expect(problems(w.element)).toEqual([])
	})
})
