import { mount } from "@vue/test-utils"
import { createMemoryHistory, createRouter } from "vue-router"
import { describe, expect, it } from "vitest"
import GateState from "@/components/shell/GateState.vue"
import type { GateReason } from "@/components/shell/gate"

const router = createRouter({ history: createMemoryHistory(), routes: [{ path: "/:x*", component: {} }] })
const reasons: GateReason[] = [
	"boot_failed",
	"no_role",
	"no_admin_role",
	"no_skill_role",
	"no_agent_role",
	"no_agent_user_role",
	"off_disabled",
	"off_no_provider",
	"off_untested",
]

describe("GateState", () => {
	it.each(reasons)("%s shows title and text", (reason) => {
		const wrapper = mount(GateState, { props: { reason, isAdmin: false }, global: { plugins: [router] } })
		expect(wrapper.get("h1").text().length).toBeGreaterThan(5)
		expect(wrapper.get("p").text().length).toBeGreaterThan(5)
		expect(wrapper.find("section").attributes("aria-labelledby")).toBe("gate-title")
	})
	it("offers reload on boot_failed", async () => {
		const wrapper = mount(GateState, {
			props: { reason: "boot_failed", isAdmin: false },
			global: { plugins: [router] },
		})
		await wrapper.get("button").trigger("click")
		expect(wrapper.emitted("reload")).toHaveLength(1)
	})
	it("links admins to settings, tells others to ask", () => {
		const admin = mount(GateState, {
			props: { reason: "off_no_provider", isAdmin: true },
			global: { plugins: [router] },
		})
		expect(admin.get("a").attributes("href")).toBe("/settings/providers")
		const user = mount(GateState, {
			props: { reason: "off_disabled", isAdmin: false },
			global: { plugins: [router] },
		})
		expect(user.find("a").exists()).toBe(false)
		expect(user.text()).toContain("Ask a Compass admin")
	})
})
