import { beforeEach, describe, expect, it, vi } from "vitest"
import { flushPromises, mount } from "@vue/test-utils"
import PrivateAddressApproval from "@/components/admin/PrivateAddressApproval.vue"
import { normalizeAddress } from "@/utils/address"
import { ok } from "./admin-helpers"

vi.mock("@/api/admin", () => ({ approvePrivateAddress: vi.fn() }))
import { approvePrivateAddress } from "@/api/admin"

beforeEach(() => {
	vi.resetAllMocks()
	document.body.innerHTML = ""
})
const open = () => mount(PrivateAddressApproval, { props: { provider: "p", address: "10.0.0.5:80" }, attachTo: document.body })
const q = (sel: string) => document.body.querySelector<HTMLElement>(sel)

describe("PrivateAddressApproval", () => {
	it("shows the address and sends nothing without a click", async () => {
		const w = open()
		await flushPromises()
		await vi.waitFor(() => expect(q("[data-test=address]")?.textContent).toBe("10.0.0.5:80"), { timeout: 5000 })
		expect(document.body.textContent).toContain("This address is on a private network.")
		expect(approvePrivateAddress).not.toHaveBeenCalled()
		expect(w.emitted("approved")).toBeUndefined()
	})

	it("approves only on its own click", async () => {
		vi.mocked(approvePrivateAddress).mockResolvedValue(ok({ provider: "p", approved: true, address: "10.0.0.5:80" }) as never)
		const w = open()
		await flushPromises()
		await vi.waitFor(() => expect(q("[data-test=approve]")).not.toBeNull(), { timeout: 5000 })
		q("[data-test=approve]")!.click()
		await flushPromises()
		expect(approvePrivateAddress).toHaveBeenCalledWith("p", "10.0.0.5:80")
		expect(w.emitted("approved")).toHaveLength(1)
	})

	it("cancel changes nothing", async () => {
		const w = open()
		await flushPromises()
		await vi.waitFor(() => expect(q("[data-test=cancel]")).not.toBeNull(), { timeout: 5000 })
		q("[data-test=cancel]")!.click()
		await flushPromises()
		expect(approvePrivateAddress).not.toHaveBeenCalled()
		expect(w.emitted("cancel")).toHaveLength(1)
	})

	it("uses the normalized host:port format", () => {
		expect(normalizeAddress("http://10.0.0.5")).toBe("10.0.0.5:80")
	})
})
