import { describe, expect, it } from "vitest"
import { gateFor } from "@/components/shell/gate"
import type { BootState } from "@/composables/useBoot"
import { validBoot } from "./fixtures"
import type { BootData } from "@/types/boot"

const ready = (patch: Partial<BootData> = {}, access: Partial<BootData["access"]> = {}): BootState => ({
	status: "ready",
	boot: { ...(validBoot), ...patch, access: { ...validBoot.access, ...access } },
})

describe("gateFor", () => {
	it("fails closed when boot failed", () => {
		for (const kind of ["chat", "settings", "skills"] as const) {
			expect(gateFor(kind, { status: "failed" })).toBe("boot_failed")
		}
	})
	it("user without role sees no_role", () => {
		expect(gateFor("chat", ready({}, { user: false }))).toBe("no_role")
		expect(gateFor("chat", ready())).toBeNull()
	})
	it("maps the AI state for chat", () => {
		expect(gateFor("chat", ready({ ai_state: "off_disabled" }))).toBe("off_disabled")
		expect(gateFor("chat", ready({ ai_state: "off_no_provider" }))).toBe("off_no_provider")
		expect(gateFor("chat", ready({ ai_state: "off_untested" }))).toBe("off_untested")
	})
	it("admin may open settings while AI is off", () => {
		expect(gateFor("settings", ready({ ai_state: "off_disabled" }, { admin: true }))).toBeNull()
		expect(gateFor("settings", ready())).toBe("no_admin_role")
	})
	it("skills need admin or builder", () => {
		expect(gateFor("skills", ready())).toBe("no_skill_role")
		expect(gateFor("skills", ready({}, { builder: true }))).toBeNull()
		expect(gateFor("skills", ready({}, { admin: true }))).toBeNull()
	})
})
