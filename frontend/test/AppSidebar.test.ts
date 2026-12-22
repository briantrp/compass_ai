import { flushPromises, mount } from "@vue/test-utils"
import { createPinia, setActivePinia } from "pinia"
import { createMemoryHistory, createRouter } from "vue-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import AppShell from "@/components/shell/AppShell.vue"
import AppSidebar from "@/components/shell/AppSidebar.vue"
import { SIDEBAR_STORAGE_KEY, resetSidebarForTests } from "@/composables/useSidebar"

const apiMock = vi.hoisted(() => ({ listConversations: vi.fn(), deleteConversation: vi.fn() }))
vi.mock("@/api/chat", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/api/chat")>()), ...apiMock }))

type Access = { user: boolean; admin: boolean; builder: boolean }
const router = createRouter({ history: createMemoryHistory(), routes: [{ path: "/:x*", component: {} }] })
const stamp = new Date().toISOString()
const row = (name: string, title: string) => ({
	name,
	title,
	last_message_at: stamp,
	context_doctype: null,
	context_name: null,
	context_accessible: true,
})

beforeEach(() => {
	vi.clearAllMocks()
	localStorage.clear()
	resetSidebarForTests()
	setActivePinia(createPinia())
	apiMock.listConversations.mockResolvedValue({
		ok: true,
		data: { items: [row("c1", "Invoices"), row("c2", "Holidays")], start: 0, page_length: 20, has_more: false },
	})
})

async function sidebar(access: Access) {
	const wrapper = mount(AppSidebar, { props: { access }, global: { plugins: [router] } })
	await flushPromises()
	return wrapper
}
const hrefs = (w: Awaited<ReturnType<typeof sidebar>>) => w.findAll("a").map((a) => a.attributes("href"))

describe("AppSidebar (settings)", () => {
	it("lists the settings pages for admins and the skills page for builders", async () => {
		const admin = await sidebar({ user: true, admin: true, builder: false })
		expect(hrefs(admin)).toContain("/settings/ops")
		const user = await sidebar({ user: true, admin: false, builder: false })
		expect(hrefs(user).filter((h) => h?.startsWith("/settings"))).toEqual([])
		const builder = await sidebar({ user: false, admin: false, builder: true })
		expect(hrefs(builder)).toContain("/settings/skills")
		expect(hrefs(builder)).not.toContain("/settings/ops")
	})
	it("shows the agents entry to agent builders only", async () => {
		const builder = await sidebar({ user: true, admin: false, builder: true })
		expect(hrefs(builder)).toContain("/agents")
		const admin = await sidebar({ user: true, admin: true, builder: false })
		expect(hrefs(admin)).not.toContain("/agents")
		const noUser = await sidebar({ user: false, admin: false, builder: true })
		expect(hrefs(noUser)).not.toContain("/agents")
	})
	it("leaves the settings pages out on the agent pages and links to them instead", async () => {
		await router.push("/agents/a1")
		const w = await sidebar({ user: true, admin: true, builder: true })
		expect(hrefs(w)).toContain("/agents")
		expect(hrefs(w).filter((h) => h?.startsWith("/settings"))).toEqual(["/settings/general"])
		expect(w.text()).not.toContain("Providers")
		const builder = await sidebar({ user: true, admin: false, builder: true })
		expect(hrefs(builder).filter((h) => h?.startsWith("/settings"))).toEqual(["/settings/skills"])
		await router.push("/settings/general")
	})
	it("leads back to the chat page with a normal link, the chat is another entry", async () => {
		const w = await sidebar({ user: true, admin: true, builder: false })
		expect(hrefs(w)).toContain("/compass/chat")
	})
	it("has a labelled theme toggle", async () => {
		const w = await sidebar({ user: true, admin: false, builder: false })
		expect(w.find('button[aria-label*="theme"]').exists()).toBe(true)
	})
})

describe("AppShell sidebar", () => {
	const access: Access = { user: true, admin: false, builder: false }
	it("collapses, remembers it and exposes aria-expanded", async () => {
		const w = mount(AppShell, { props: { access }, slots: { default: "<p>page</p>" }, global: { plugins: [router] } })
		await flushPromises()
		const close = w.get('button[aria-label="Close sidebar"]')
		expect(close.attributes("aria-expanded")).toBe("true")
		await close.trigger("click")
		expect(localStorage.getItem(SIDEBAR_STORAGE_KEY)).toBe("1")
		expect(w.get("#app-sidebar").attributes("inert")).toBeDefined()
		const open = w.get('button[aria-label="Open sidebar"]')
		expect(open.attributes("aria-expanded")).toBe("false")
		await open.trigger("click")
		expect(localStorage.getItem(SIDEBAR_STORAGE_KEY)).toBe("0")
		expect(w.find('button[aria-label="Open sidebar"]').exists()).toBe(false)
	})
	it("starts collapsed when the choice was stored", async () => {
		localStorage.setItem(SIDEBAR_STORAGE_KEY, "1")
		resetSidebarForTests()
		const w = mount(AppShell, { props: { access }, global: { plugins: [router] } })
		await flushPromises()
		expect(w.find('button[aria-label="Open sidebar"]').exists()).toBe(true)
	})
})
