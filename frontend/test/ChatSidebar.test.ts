import { flushPromises, mount } from "@vue/test-utils"
import { createPinia, setActivePinia } from "pinia"
import { createMemoryHistory, createRouter } from "vue-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { h } from "vue"
import { SidebarProvider } from "@/chat/ui/sidebar"
import ChatSidebar from "@/chat/shell/ChatSidebar.vue"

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
	setActivePinia(createPinia())
	apiMock.listConversations.mockResolvedValue({
		ok: true,
		data: { items: [row("c1", "Invoices"), row("c2", "Holidays")], start: 0, page_length: 20, has_more: false },
	})
})

async function sidebar(access: Access) {
	const wrapper = mount({ render: () => h(SidebarProvider, null, () => h(ChatSidebar, { access })) }, { global: { plugins: [router] } })
	await flushPromises()
	return wrapper
}
const hrefs = (w: Awaited<ReturnType<typeof sidebar>>) => w.findAll("a").map((a) => a.attributes("href"))

describe("ChatSidebar", () => {
	it("links to the settings page only for admins and builders, as a normal page load", async () => {
		expect(hrefs(await sidebar({ user: true, admin: true, builder: false }))).toContain("/compass/settings/general")
		expect(hrefs(await sidebar({ user: true, admin: false, builder: true }))).toContain("/compass/settings/skills")
		expect(hrefs(await sidebar({ user: true, admin: false, builder: false })).filter((h) => h?.includes("settings"))).toEqual([])
	})
	it("links to the agents page only for agent builders who are Compass users too", async () => {
		const agents = "/compass/agents"
		const builder = await sidebar({ user: true, admin: false, builder: true })
		expect(builder.get(`a[href="${agents}"]`).text()).toBe("Agents")
		expect(hrefs(await sidebar({ user: true, admin: true, builder: false }))).not.toContain(agents)
		expect(hrefs(await sidebar({ user: false, admin: false, builder: true }))).not.toContain(agents)
	})
	it("has a labelled theme toggle", async () => {
		const w = await sidebar({ user: true, admin: false, builder: false })
		expect(w.find('button[aria-label*="theme"]').exists()).toBe(true)
	})
	it("groups chats and filters them locally with the search field", async () => {
		const w = await sidebar({ user: true, admin: false, builder: false })
		expect(w.text()).toContain("Today")
		expect(w.text()).toContain("Invoices")
		await w.findAll("button").find((b) => b.text() === "Search")!.trigger("click")
		await w.get('input[type="search"]').setValue("holi")
		expect(w.text()).toContain("Holidays")
		expect(w.text()).not.toContain("Invoices")
		await w.get('input[type="search"]').setValue("zzz")
		expect(w.text()).toContain("No matches.")
		expect(apiMock.listConversations).toHaveBeenCalledTimes(1)
	})
	it("says so when there are no chats", async () => {
		apiMock.listConversations.mockResolvedValue({ ok: true, data: { items: [], start: 0, page_length: 20, has_more: false } })
		const w = await sidebar({ user: true, admin: false, builder: false })
		expect(w.text()).toContain("No conversations yet. Start one.")
	})
})
