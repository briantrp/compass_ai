import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { enableAutoUnmount, flushPromises, mount } from "@vue/test-utils"
import PrivateAddressApproval from "@/components/admin/PrivateAddressApproval.vue"
import { normalizeAddress } from "@/utils/address"
import { ok } from "./admin-helpers"

vi.mock("@/api/admin", () => ({ approvePrivateAddress: vi.fn() }))
import { approvePrivateAddress } from "@/api/admin"

beforeEach(() => {
	vi.resetAllMocks()
	document.body.innerHTML = ""
})
const q = (sel: string) => document.body.querySelector<HTMLElement>(sel)

// The frappe-ui Dialog focuses its content one animation frame after it opens. If the content is gone by
// then, it calls querySelector on a comment node: wait for that frame, and unmount after every test.
enableAutoUnmount(afterEach)

async function open() {
	const wrapper = mount(PrivateAddressApproval, { props: { provider: "p", address: "10.0.0.5:80" }, attachTo: document.body })
	await flushPromises()
	await vi.waitFor(() => expect(q("[data-test=address]")).not.toBeNull(), { timeout: 5000 })
	await new Promise((resolve) => requestAnimationFrame(resolve))
	return wrapper
}

describe("PrivateAddressApproval", () => {
	it("shows the address and sends nothing without a click", async () => {
		const w = await open()
		expect(q("[data-test=address]")?.textContent).toBe("10.0.0.5:80")
		expect(document.body.textContent).toContain("This address is on a private network.")
		expect(approvePrivateAddress).not.toHaveBeenCalled()
		expect(w.emitted("approved")).toBeUndefined()
	})

	it("approves only on its own click", async () => {
		vi.mocked(approvePrivateAddress).mockResolvedValue(ok({ provider: "p", approved: true, address: "10.0.0.5:80" }) as never)
		const w = await open()
		q("[data-test=approve]")!.click()
		await flushPromises()
		expect(approvePrivateAddress).toHaveBeenCalledWith("p", "10.0.0.5:80")
		expect(w.emitted("approved")).toHaveLength(1)
	})

	it("cancel changes nothing", async () => {
		const w = await open()
		q("[data-test=cancel]")!.click()
		await flushPromises()
		expect(approvePrivateAddress).not.toHaveBeenCalled()
		expect(w.emitted("cancel")).toHaveLength(1)
	})

	it("uses the normalized host:port format", () => {
		expect(normalizeAddress("http://10.0.0.5")).toBe("10.0.0.5:80")
	})
})
