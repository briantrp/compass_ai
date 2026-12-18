import { describe, expect, it, vi } from "vitest"
import { flushPromises, mount } from "@vue/test-utils"
import ReindexConfirm from "@/components/admin/ReindexConfirm.vue"
import { reindexSignature } from "@/utils/signature"

const q = (sel: string) => document.body.querySelector<HTMLElement>(sel)
const open = async (signature: string | null) => {
	document.body.innerHTML = ""
	const w = mount(ReindexConfirm, { props: { signature, documents: 12 }, attachTo: document.body })
	await vi.waitFor(() => expect(q("[data-test=confirm]")).not.toBeNull(), { timeout: 5000 })
	await flushPromises()
	return w
}

describe("ReindexConfirm", () => {
	it("builds the signature as provider|model|dimension", () => {
		expect(reindexSignature("emb", "m3", 1024)).toBe("emb|m3|1024")
		expect(reindexSignature("emb", "m3", null)).toBeNull()
	})

	it("is locked while the dimension is unknown", async () => {
		const w = await open(null)
		expect(document.body.textContent).toContain("The embedding size is not known yet. Test the provider first.")
		q("[data-test=confirm]")!.click()
		await flushPromises()
		expect(w.emitted("confirm")).toBeUndefined()
	})

	it("emits the signature only on the confirm click", async () => {
		const w = await open("emb|m3|1024")
		expect(w.emitted("confirm")).toBeUndefined()
		expect(document.body.textContent).toContain("Rebuilding the search index takes a while.")
		q("[data-test=confirm]")!.click()
		await flushPromises()
		expect(w.emitted("confirm")![0]).toEqual(["emb|m3|1024"])
	})
})
