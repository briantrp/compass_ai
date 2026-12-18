import { beforeEach, describe, expect, it, vi } from "vitest"
import { flushPromises } from "@vue/test-utils"
import SkillForm from "@/views/settings/SkillForm.vue"
import { mountAt, ok } from "./admin-helpers"

vi.mock("@/api/settings", () => ({ getDoc: vi.fn(), saveDoc: vi.fn(), insertDoc: vi.fn() }))
vi.mock("@/api/admin", () => ({ listToolsSkills: vi.fn() }))
import { listToolsSkills } from "@/api/admin"
import { getDoc, insertDoc, saveDoc } from "@/api/settings"

const skill = { doctype: "Compass Skill", name: "mine", modified: "t", skill_name: "mine", description: "d", instructions: "do x", origin: "manual" }
beforeEach(() => vi.resetAllMocks())

describe("SkillForm", () => {
	it("shows the permission notice", async () => {
		vi.mocked(getDoc).mockResolvedValue(ok(skill) as never)
		const w = await mountAt(SkillForm, "/settings/skills/mine", "/settings/skills/:name")
		expect(w.text()).toContain("It cannot give access to more data.")
	})

	it("saves an own skill", async () => {
		vi.mocked(getDoc).mockResolvedValue(ok(skill) as never)
		vi.mocked(saveDoc).mockResolvedValue(ok({ ...skill, instructions: "do y" }) as never)
		const w = await mountAt(SkillForm, "/settings/skills/mine", "/settings/skills/:name")
		await w.find("textarea[rows], textarea:last-of-type").setValue("do y")
		const save = w.findAll("button").find((b) => b.text() === "Save")!
		await save.trigger("click")
		await flushPromises()
		expect(vi.mocked(saveDoc).mock.calls[0]![0]).toMatchObject({ name: "mine", modified: "t" })
	})

	it("creates a new skill", async () => {
		vi.mocked(insertDoc).mockResolvedValue(ok(skill) as never)
		const w = await mountAt(SkillForm, "/settings/skills/new", "/settings/skills/:name")
		const [name] = w.findAll("input")
		await name!.setValue("mine")
		const [desc, instr] = w.findAll("textarea")
		await desc!.setValue("d")
		await instr!.setValue("do x")
		await w.find("form").trigger("submit")
		await flushPromises()
		expect(insertDoc).toHaveBeenCalled()
	})

	it("is read-only for a hook skill with the banner", async () => {
		vi.mocked(listToolsSkills).mockResolvedValue(
			ok([{ key: "skill:acme:report", kind: "skill", origin: "acme", name: "report", description: "Reports", enabled: true, state: "ok" }]) as never,
		)
		const w = await mountAt(SkillForm, "/settings/skills/hook:acme:report", "/settings/skills/:name")
		expect(w.find("[data-test=hook-banner]").text()).toBe("This skill comes from the app acme and cannot be edited here.")
		expect(w.findAll("button").some((b) => b.text() === "Save")).toBe(false)
		expect(w.find("textarea").attributes("disabled")).toBeDefined()
	})
})
