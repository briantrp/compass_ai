import axe from "axe-core"
import { flushPromises } from "@vue/test-utils"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { parseAgent, parseRun } from "@/api/agents"
import { setRealtime } from "@/api/transport"
import { gateFor } from "@/components/shell/gate"
import AgentForm from "@/views/agents/AgentForm.vue"
import AgentList from "@/views/agents/AgentList.vue"
import AgentRuns from "@/views/agents/AgentRuns.vue"
import { bootData, fail, mountAt, ok } from "./admin-helpers"

const api = vi.hoisted(() => ({
	listAgents: vi.fn(),
	getAgent: vi.fn(),
	saveAgent: vi.fn(),
	deleteAgent: vi.fn(),
	runAgent: vi.fn(),
	listRuns: vi.fn(),
	getRun: vi.fn(),
	listAgentTools: vi.fn(),
}))
vi.mock("@/api/agents", async (importOriginal) => ({ ...(await importOriginal<typeof import("@/api/agents")>()), ...api }))

// the dicts as compass_ai.api.agents returns them
const agentDict = {
	name: "a1",
	title: "Overdue check",
	schedule: "daily",
	enabled: 0,
	next_run_on: null,
	last_run_on: null,
	stopped_reason: null,
	modified: "2026-12-22 10:00:00",
	instructions: "Look for overdue invoices",
	tools: ["add_comment"],
}
const runDict = {
	name: "r1",
	agent: "a1",
	status: "waiting_approval",
	error: "",
	steps: 2,
	tokens_in: 10,
	tokens_out: 5,
	creation: "2026-12-22 10:00:00.000000",
	started_on: null,
	finished_on: null,
	result: "Two invoices are <b>late</b> [1], [2] and [7].\nSee  above.",
	tool_log: [{ name: "add_comment", summary: "x", status: "ok", duration_ms: 3 }],
	sources: [
		{ n: 1, doctype: "Sales Invoice", docname: "S-1", label: "Muster AG", accessible: true },
		{ n: 2, accessible: false },
	],
	actions: [{ name: "p1", tool: "add_comment", status: "pending", reference_doctype: "Sales Invoice", reference_name: "S-1" }],
}
const agent = parseAgent(agentDict)!
const run = parseRun(runDict)!
const page = <T>(items: T[]) => ok({ items, hasMore: false })

/** The shared socket of the page, reduced to what the run list uses. */
function fakeSocket() {
	const handlers = new Set<(payload: unknown) => void>()
	const reconnects = new Set<() => void>()
	const close = vi.fn()
	setRealtime({
		subscribe(event, handler) {
			if (event === "compass_ai:agent_run") handlers.add(handler)
			return () => handlers.delete(handler)
		},
		onReconnect(handler) {
			reconnects.add(handler)
			return () => reconnects.delete(handler)
		},
		close,
	})
	return {
		handlers,
		reconnects,
		close,
		emit: (payload: unknown) => handlers.forEach((h) => h(payload)),
		reconnect: () => reconnects.forEach((h) => h()),
	}
}
let socket: ReturnType<typeof fakeSocket>
const form = () => mountAt(AgentForm, "/agents/a1", "/agents/:name", { builder: true })

beforeEach(() => {
	vi.resetAllMocks()
	socket = fakeSocket()
	api.listAgentTools.mockResolvedValue(ok([{ name: "add_comment", description: "Adds a comment", read_only: false }]))
	api.listRuns.mockResolvedValue(page([run]))
	api.getAgent.mockResolvedValue(ok(agent))
})

describe("agents gate", () => {
	it("is for agent builders only, an admin without the role is not enough", () => {
		const ready = (builder: boolean) => ({ status: "ready" as const, boot: bootData({ admin: true, builder }) })
		expect(gateFor("agents", ready(true))).toBeNull()
		expect(gateFor("agents", ready(false))).toBe("no_agent_role")
	})
	it("names the missing role Compass User, the server refuses a builder without it", () => {
		const boot = bootData({ user: false, admin: false, builder: true })
		expect(gateFor("agents", { status: "ready", boot })).toBe("no_agent_user_role")
	})
})

describe("AgentList", () => {
	it("lists the agents with schedule, state and last run", async () => {
		api.listAgents.mockResolvedValue(page([{ ...agent, last_status: "done" }]))
		const w = await mountAt(AgentList)
		expect(w.get("[data-test=row]").text()).toContain("Overdue check")
		expect(w.get("[data-test=row]").text()).toContain("Daily")
		expect(w.get("[data-test=row]").text()).toContain("Done")
	})
	it("says when there is none", async () => {
		api.listAgents.mockResolvedValue(page([]))
		expect((await mountAt(AgentList)).find("[data-test=empty]").exists()).toBe(true)
	})
})

describe("AgentForm", () => {
	it("creates an agent with the chosen tools and switched off by default", async () => {
		api.saveAgent.mockResolvedValue(ok(agent))
		const w = await mountAt(AgentForm, "/agents/new", "/agents/:name", { builder: true })
		expect(w.find("[data-test=run-now]").exists()).toBe(false)
		await w.get("input").setValue("Overdue check")
		await w.get("textarea").setValue("Look for overdue invoices")
		await w.get("[data-test=tool] input").setValue(true)
		await w.get("form").trigger("submit")
		await flushPromises()
		expect(api.saveAgent).toHaveBeenCalledWith(null, {
			title: "Overdue check",
			instructions: "Look for overdue invoices",
			tools: ["add_comment"],
			schedule: "daily",
			enabled: false,
		})
	})

	it("runs a saved agent, and blocks the run while edits are unsaved", async () => {
		api.runAgent.mockResolvedValue(ok({ run: "r2" }))
		const w = await form()
		await w.get("[data-test=run-now]").trigger("click")
		await flushPromises()
		expect(api.runAgent).toHaveBeenCalledWith("a1")
		expect(api.listRuns).toHaveBeenCalledTimes(2)
		await w.get("textarea").setValue("changed")
		expect(w.get("[data-test=run-now]").attributes("disabled")).toBeDefined()
	})

	it("shows why a run could not start, without the code", async () => {
		api.runAgent.mockResolvedValue(fail(417, "run_active: A run of this agent is not finished yet."))
		const w = await form()
		await w.get("[data-test=run-now]").trigger("click")
		await flushPromises()
		expect(w.text()).toContain("A run of this agent is not finished yet.")
		expect(w.text()).not.toContain("run_active")
	})

	it("deletes only after a confirmation", async () => {
		const confirm = vi.spyOn(window, "confirm").mockReturnValue(false)
		const w = await form()
		await w.get("[data-test=delete]").trigger("click")
		expect(api.deleteAgent).not.toHaveBeenCalled()
		confirm.mockRestore()
	})

	it("deletes after the confirmation and goes back to the list, without the unsaved changes question", async () => {
		const confirm = vi.spyOn(window, "confirm").mockReturnValue(true)
		api.deleteAgent.mockResolvedValue(ok(true))
		const w = await form()
		const push = vi.spyOn(w.vm.$router, "push")
		await w.get("textarea").setValue("changed")
		await w.get("[data-test=delete]").trigger("click")
		await flushPromises()
		expect(api.deleteAgent).toHaveBeenCalledWith("a1")
		expect(push).toHaveBeenCalledWith("/agents")
		expect(confirm).toHaveBeenCalledTimes(1)
		confirm.mockRestore()
	})

	it("stays on the page and says so when the delete fails", async () => {
		const confirm = vi.spyOn(window, "confirm").mockReturnValue(true)
		api.deleteAgent.mockResolvedValue(fail(417, ""))
		const w = await form()
		const push = vi.spyOn(w.vm.$router, "push")
		await w.get("[data-test=delete]").trigger("click")
		await flushPromises()
		expect(w.get("[role=alert]").text()).toBe("Could not delete the agent.")
		expect(push).not.toHaveBeenCalled()
		confirm.mockRestore()
	})
})

describe("AgentRuns", () => {
	it("opens a run with its result as plain text and the linked proposals", async () => {
		api.getRun.mockResolvedValue(ok(run))
		const w = await mountAt({ components: { AgentRuns }, template: '<AgentRuns agent="a1" />' })
		await w.get("[data-test=run] button").trigger("click")
		await flushPromises()
		const detail = w.get("[data-test=run-detail]")
		expect(detail.text()).toContain("Two invoices are <b>late</b> [1]")
		expect(detail.find("b").exists()).toBe(false)
		expect(detail.get("[data-test=action]").text()).toContain("Sales Invoice S-1 (Pending)")
		expect(detail.find('a[href="/compass/approvals"]').exists()).toBe(true)
	})

	it("links [n] to its source and hides a source that may not be read any more", async () => {
		api.getRun.mockResolvedValue(ok(run))
		const w = await mountAt({ components: { AgentRuns }, template: '<AgentRuns agent="a1" />' })
		await w.get("[data-test=run] button").trigger("click")
		await flushPromises()
		const result = w.get("[data-test=result]")
		// line breaks and spaces of the result survive
		expect(result.element.textContent).toBe(runDict.result)
		const links = result.findAll("a")
		expect(links.map((a) => a.text())).toEqual(["[1]"])
		expect(links[0]!.attributes("href")).toBe("/desk/sales-invoice/S-1")
		expect(links[0]!.attributes("aria-label")).toBe("[1] Muster AG, Sales Invoice")
		const sources = w.findAll("[data-test=source]")
		expect(sources.map((s) => s.text())).toEqual(["[1] Muster AG, Sales Invoice", "[2] Source no longer available"])
		expect(sources[1]!.find("a").exists()).toBe(false)
	})

	it("keeps the runs when a reload fails, and announces a changed state", async () => {
		const w = await mountAt({ components: { AgentRuns }, template: '<AgentRuns agent="a1" />' })
		expect(w.get("[data-test=run-news]").text()).toBe("")
		api.listRuns.mockResolvedValueOnce(page([{ ...run, status: "done" }]))
		await w.get("[data-test=reload-runs]").trigger("click")
		await flushPromises()
		expect(w.get("[data-test=run-news]").text()).toBe("2026-12-22 10:00 Done")
		api.listRuns.mockResolvedValueOnce(fail(500))
		await w.get("[data-test=reload-runs]").trigger("click")
		await flushPromises()
		expect(w.find("[role=alert]").exists()).toBe(true)
		expect(w.findAll("[data-test=run]")).toHaveLength(1)
	})

	it("polls while a run is being worked on and stops with the page", async () => {
		vi.useFakeTimers()
		api.listRuns.mockResolvedValue(page([{ ...run, status: "running" }]))
		const w = await mountAt({ components: { AgentRuns }, template: '<AgentRuns agent="a1" />' })
		await vi.advanceTimersByTimeAsync(5000)
		expect(api.listRuns).toHaveBeenCalledTimes(2)
		w.unmount()
		await vi.advanceTimersByTimeAsync(20000)
		expect(api.listRuns).toHaveBeenCalledTimes(2)
		vi.useRealTimers()
	})
})

describe("AgentRuns polling", () => {
	const row = (name: string, status = "done") => ({ ...run, name, status })
	const listed = (items: unknown[], hasMore: boolean) => ok({ items, hasMore })
	const mountRuns = () => mountAt({ components: { AgentRuns }, template: '<AgentRuns agent="a1" />' })
	const texts = (w: Awaited<ReturnType<typeof mountRuns>>) => w.findAll("[data-test=run]").map((r) => r.text())
	const at = (n: number) => `2026-12-22 10:0${n}:00.000000`
	const line = (n: number, status: string) => `2026-12-22 10:0${n}${status}`
	const loadMore = async (w: Awaited<ReturnType<typeof mountRuns>>) => {
		await w.findAll("button").find((b) => b.text() === "Load more")!.trigger("click")
		await flushPromises()
	}
	const r = (n: number, status = "done") => ({ ...row(`r${n}`, status), creation: at(n) })

	beforeEach(() => {
		vi.useFakeTimers()
	})
	afterEach(() => {
		vi.useRealTimers()
		document.body.innerHTML = ""
	})

	it("keeps the runs added with Load more and updates the first page", async () => {
		api.listRuns.mockResolvedValueOnce(listed([r(4, "running"), r(3)], true))
		const w = await mountRuns()
		api.listRuns.mockResolvedValueOnce(listed([r(2), r(1)], false))
		await loadMore(w)
		api.listRuns.mockResolvedValueOnce(listed([r(5, "running"), r(4)], true))
		await vi.advanceTimersByTimeAsync(5000)
		expect(api.listRuns).toHaveBeenLastCalledWith("a1", 0)
		expect(texts(w)).toEqual([
			line(5, "Running"),
			line(4, "Done"),
			line(3, "Done"),
			line(2, "Done"),
			line(1, "Done"),
		])
		// everything is loaded, the has_more of the first page must not bring the button back
		expect(w.text()).not.toContain("Load more")
		w.unmount()
	})

	it("starts again at the first page when it no longer meets the loaded runs", async () => {
		api.listRuns.mockResolvedValueOnce(listed([r(2, "running"), r(1)], false))
		const w = await mountRuns()
		api.listRuns.mockResolvedValueOnce(listed([r(6), r(5)], true))
		await vi.advanceTimersByTimeAsync(5000)
		expect(texts(w)).toEqual([line(6, "Done"), line(5, "Done")])
		expect(w.text()).toContain("Load more")
		w.unmount()
	})

	it("drops loaded runs that the server no longer has", async () => {
		api.listRuns.mockResolvedValueOnce(listed([r(3, "running"), r(2)], true))
		const w = await mountRuns()
		api.listRuns.mockResolvedValueOnce(listed([r(1)], false))
		await loadMore(w)
		api.listRuns.mockResolvedValueOnce(listed([r(3), r(2)], false))
		await vi.advanceTimersByTimeAsync(5000)
		expect(texts(w)).toEqual([line(3, "Done"), line(2, "Done")])
		w.unmount()
	})

	it("shows a run once when a new run moved the pages before Load more", async () => {
		api.listRuns.mockResolvedValueOnce(listed([r(3), r(2)], true))
		const w = await mountRuns()
		api.listRuns.mockResolvedValueOnce(listed([r(2), r(1)], false))
		await loadMore(w)
		expect(texts(w)).toEqual([line(3, "Done"), line(2, "Done"), line(1, "Done")])
		w.unmount()
	})

	it("polls on after a failed poll, waits longer, and returns to the normal pace", async () => {
		api.listRuns.mockResolvedValue(listed([r(1, "running")], false))
		const w = await mountRuns()
		api.listRuns.mockResolvedValueOnce(fail(500))
		await vi.advanceTimersByTimeAsync(5000)
		expect(w.find("[role=alert]").exists()).toBe(true)
		expect(api.listRuns).toHaveBeenCalledTimes(2)
		await vi.advanceTimersByTimeAsync(9999)
		expect(api.listRuns).toHaveBeenCalledTimes(2)
		await vi.advanceTimersByTimeAsync(1)
		expect(api.listRuns).toHaveBeenCalledTimes(3)
		expect(w.find("[role=alert]").exists()).toBe(false)
		await vi.advanceTimersByTimeAsync(5000)
		expect(api.listRuns).toHaveBeenCalledTimes(4)
		w.unmount()
	})

	it("gives up after five retries, and Reload starts the polling again", async () => {
		api.listRuns.mockResolvedValueOnce(listed([r(1, "running")], false))
		const w = await mountRuns()
		api.listRuns.mockResolvedValue(fail(500))
		await vi.advanceTimersByTimeAsync(600_000)
		// first load, failed poll, five retries
		expect(api.listRuns).toHaveBeenCalledTimes(7)
		expect(w.find("[role=alert]").exists()).toBe(true)
		api.listRuns.mockResolvedValue(listed([r(1, "running")], false))
		await w.get("[data-test=reload-runs]").trigger("click")
		await vi.advanceTimersByTimeAsync(5000)
		expect(api.listRuns).toHaveBeenCalledTimes(9)
		w.unmount()
	})

	it("keeps polling when Load more fails", async () => {
		api.listRuns.mockResolvedValue(listed([r(2, "running"), r(1)], true))
		const w = await mountRuns()
		api.listRuns.mockResolvedValueOnce(fail(500))
		await loadMore(w)
		await vi.advanceTimersByTimeAsync(10_000)
		expect(api.listRuns).toHaveBeenCalledTimes(3)
		w.unmount()
	})

	it("does not retry when the right or the session is gone", async () => {
		api.listRuns.mockResolvedValueOnce(listed([r(1, "running")], false))
		const w = await mountRuns()
		const refused = fail(403)
		api.listRuns.mockResolvedValue({ ...refused, error: { ...refused.error, code: "permission" } })
		await vi.advanceTimersByTimeAsync(600_000)
		expect(api.listRuns).toHaveBeenCalledTimes(2)
		expect(w.find("[role=alert]").exists()).toBe(true)
		w.unmount()
	})

	it("does not retry once the page is closed", async () => {
		api.listRuns.mockResolvedValueOnce(listed([r(1, "running")], false))
		const w = await mountRuns()
		api.listRuns.mockResolvedValue(fail(500))
		await vi.advanceTimersByTimeAsync(5000)
		w.unmount()
		await vi.advanceTimersByTimeAsync(600_000)
		expect(api.listRuns).toHaveBeenCalledTimes(2)
	})
})

describe("AgentRuns realtime", () => {
	const event = (patch: Record<string, unknown> = {}) => ({ run: "r1", agent: "a1", status: "done", error: "", ...patch })
	const mountRuns = () => mountAt({ components: { AgentRuns }, template: '<AgentRuns agent="a1" />' })
	const row = (n: number, status = "done") => ({ ...run, name: `r${n}`, status, creation: `2026-12-22 10:0${n}:00.000000` })
	/** A request that stays open until the test answers it. */
	const pending = () => {
		let answer!: (value: unknown) => void
		api.listRuns.mockReturnValueOnce(new Promise((resolve) => (answer = resolve)))
		return async (value: unknown) => {
			answer(value)
			await flushPromises()
		}
	}

	afterEach(() => {
		vi.useRealTimers()
		document.body.innerHTML = ""
	})

	it("shows a run that waited for approval as done, which polling does not follow", async () => {
		const w = await mountRuns()
		expect(w.get("[data-test=run]").text()).toContain("Waiting for approval")
		api.listRuns.mockResolvedValueOnce(page([{ ...run, status: "done" }]))
		socket.emit(event())
		await flushPromises()
		expect(api.listRuns).toHaveBeenLastCalledWith("a1", 0)
		expect(w.get("[data-test=run]").text()).toContain("Done")
		expect(w.get("[data-test=run-news]").text()).toBe("2026-12-22 10:00 Done")
		w.unmount()
	})

	it("ignores another agent and a malformed event", async () => {
		const w = await mountRuns()
		for (const payload of [event({ agent: "a2" }), null, "a1", {}]) socket.emit(payload)
		await flushPromises()
		expect(api.listRuns).toHaveBeenCalledTimes(1)
		w.unmount()
	})

	it("does not drop a running Load more, and reloads the newest page after it", async () => {
		api.listRuns.mockResolvedValueOnce(ok({ items: [row(3, "waiting_approval"), row(2)], hasMore: true }))
		const w = await mountRuns()
		const answer = pending()
		await w.findAll("button").find((b) => b.text() === "Load more")!.trigger("click")
		socket.emit(event({ run: "r3" }))
		socket.emit(event({ run: "r3" }))
		expect(api.listRuns).toHaveBeenCalledTimes(2)
		api.listRuns.mockResolvedValueOnce(ok({ items: [row(3), row(2)], hasMore: true }))
		await answer(ok({ items: [row(1)], hasMore: false }))
		// two events during one request cost one more request
		expect(api.listRuns).toHaveBeenCalledTimes(3)
		expect(w.findAll("[data-test=run]").map((r) => r.text())).toEqual([
			"2026-12-22 10:03Done",
			"2026-12-22 10:02Done",
			"2026-12-22 10:01Done",
		])
		w.unmount()
	})

	it("does not ask again after an event when the right is gone", async () => {
		const answer = pending()
		const w = await mountRuns()
		socket.emit(event())
		const refused = fail(403)
		await answer({ ...refused, error: { ...refused.error, code: "permission" } })
		expect(api.listRuns).toHaveBeenCalledTimes(1)
		w.unmount()
	})

	it("catches up after a reconnect", async () => {
		const w = await mountRuns()
		socket.reconnect()
		await flushPromises()
		expect(api.listRuns).toHaveBeenCalledTimes(2)
		w.unmount()
	})

	it("replaces the waiting poll instead of adding a second one", async () => {
		vi.useFakeTimers()
		api.listRuns.mockResolvedValue(page([{ ...run, status: "running" }]))
		const w = await mountRuns()
		await vi.advanceTimersByTimeAsync(4000)
		socket.emit(event({ status: "running" }))
		await vi.advanceTimersByTimeAsync(4999)
		expect(api.listRuns).toHaveBeenCalledTimes(2)
		await vi.advanceTimersByTimeAsync(1)
		expect(api.listRuns).toHaveBeenCalledTimes(3)
		w.unmount()
	})

	it("unsubscribes with the page and leaves the shared socket open", async () => {
		const w = await mountRuns()
		expect(socket.handlers.size).toBe(1)
		w.unmount()
		expect(socket.handlers.size).toBe(0)
		expect(socket.reconnects.size).toBe(0)
		expect(socket.close).not.toHaveBeenCalled()
	})
})

describe("agents accessibility", () => {
	// jsdom has no layout, so contrast is not checked; `region` belongs to the shell around these pages
	const rules = { rules: { "color-contrast": { enabled: false }, region: { enabled: false } } }
	const violations = async (el: Element) =>
		(await axe.run(el, rules)).violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.html).join(" ")}`)

	it("list, form with an open run, and a stopped agent have no axe violations", async () => {
		document.body.innerHTML = ""
		api.listAgents.mockResolvedValue(page([{ ...agent, last_status: "done" }]))
		const list = await mountAt(AgentList)
		expect(await violations(list.element.parentElement!)).toEqual([])
		list.unmount()
		api.getRun.mockResolvedValue(ok(run))
		api.getAgent.mockResolvedValue(ok({ ...agent, stopped_reason: "role_lost" }))
		const w = await form()
		await w.get("[data-test=run] button").trigger("click")
		await flushPromises()
		expect(w.get("[data-test=run] button").attributes("aria-expanded")).toBe("true")
		expect(await violations(w.element.parentElement!)).toEqual([])
	})
})
