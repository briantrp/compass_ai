import { describe, expect, it, vi } from "vitest"
import { mount } from "@vue/test-utils"
import { createMemoryHistory, createRouter } from "vue-router"
import { routes } from "@/router"
import GateState from "@/components/shell/GateState.vue"
import { gateFor } from "@/components/shell/gate"
import { bootData } from "./admin-helpers"

vi.mock("frappe-ui", () => ({ frappeRequest: vi.fn() }))
import { frappeRequest } from "frappe-ui"

const ready = (access: Parameters<typeof bootData>[0]) => ({ status: "ready" as const, boot: bootData(access) })

describe("settings gate (PERM-04)", () => {
	it("lets an admin open every settings route", () => {
		for (const kind of ["settings", "skills"] as const) expect(gateFor(kind, ready({ admin: true }))).toBeNull()
	})

	it("shows GateState to a normal user and makes no server call", () => {
		const state = ready({ admin: false, builder: false })
		expect(gateFor("settings", state)).toBe("no_admin_role")
		expect(gateFor("skills", state)).toBe("no_skill_role")
		const w = mount(GateState, { props: { reason: "no_admin_role", isAdmin: false }, global: { stubs: { RouterLink: true } } })
		expect(w.text()).toContain("Compass Admin")
		expect(frappeRequest).not.toHaveBeenCalled()
	})

	it("lets a builder see only the skill routes", () => {
		const state = ready({ admin: false, builder: true })
		expect(gateFor("skills", state)).toBeNull()
		expect(gateFor("settings", state)).toBe("no_admin_role")
	})

	it("points every settings route at a real page", async () => {
		const router = createRouter({ history: createMemoryHistory(), routes })
		const placeholder = (await import("@/views/PlaceholderView.vue")).default
		for (const record of router.getRoutes()) {
			if (typeof record.meta.kind === "string" && record.meta.kind !== "chat" && record.components?.default) {
				const loaded = await (record.components.default as () => Promise<{ default: unknown }>)()
				expect(loaded.default, String(record.name)).not.toBe(placeholder)
			}
		}
	})
})
