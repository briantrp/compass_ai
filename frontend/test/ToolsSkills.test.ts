import { beforeEach, describe, expect, it, vi } from "vitest"
import { flushPromises } from "@vue/test-utils"
import ToolsSkills from "@/views/settings/ToolsSkills.vue"
import { mountAt, ok, settingsDoc } from "./admin-helpers"

vi.mock("@/api/settings", () => ({ getDoc: vi.fn(), saveDoc: vi.fn() }))
vi.mock("@/api/admin", () => ({ listToolsSkills: vi.fn() }))
import { listToolsSkills } from "@/api/admin"
import { getDoc, saveDoc } from "@/api/settings"

const items = [
	{ key: "tool:compass:search", kind: "tool", origin: "compass", name: "search", description: "d", enabled: true, state: "ok" },
	{ key: "tool:other_app:lookup", kind: "tool", origin: "other_app", name: "lookup", description: "d", enabled: false, state: "ok" },
]
beforeEach(() => {
	vi.resetAllMocks()
	vi.mocked(listToolsSkills).mockResolvedValue(ok(items) as never)
	vi.mocked(getDoc).mockResolvedValue(ok(settingsDoc({ tool_overrides: [{ name: "r1", tool_key: "tool:compass:search", enabled: 1 }] })) as never)
	vi.mocked(saveDoc).mockImplementation(async (d) => ok(d) as never)
})

describe("ToolsSkills", () => {
	it("an admin switches an own tool off: explicit row, never a delete", async () => {
		const w = await mountAt(ToolsSkills)
		const rows = w.findAll("[data-test=tool-row]")
		await rows[0]!.find("[role=switch], button[role=switch], input").trigger("click")
		const save = w.findAll("button").find((b) => b.text() === "Save")!
		await save.trigger("click")
		await flushPromises()
		const sent = vi.mocked(saveDoc).mock.calls[0]![0] as unknown as { tool_overrides: { tool_key: string; enabled: number; name?: string }[] }
		expect(sent.tool_overrides).toEqual([{ name: "r1", tool_key: "tool:compass:search", enabled: 0 }])
	})

	it("keeps a tool of another app locked with the origin shown", async () => {
		const w = await mountAt(ToolsSkills)
		const foreign = w.findAll("[data-test=tool-row]")[1]!
		expect(foreign.text()).toContain("other_app")
		expect(foreign.find("span[title]").attributes("title")).toBe("Managed by other_app.")
		const sw = foreign.find("[role=switch], button[role=switch], input")
		expect(sw.attributes("disabled") ?? sw.attributes("data-disabled")).toBeDefined()
	})
})
