import { nextTick, ref } from "vue"
import { describe, expect, it, vi } from "vitest"
import type { StreamState } from "@/api/stream"
import { useSendQueue } from "@/composables/useSendQueue"

describe("useSendQueue", () => {
	it("sends queued questions one by one after each answer", async () => {
		const state = ref<StreamState>({ status: "streaming", text: "", reasoning: "", tools: [], sources: [], notices: [], degraded: false })
		const sendNow = vi.fn(async (text: string) => {
			state.value = { status: "waiting" }
			return text
		})
		const queue = useSendQueue(state, sendNow)
		queue.add("first")
		queue.add("second")
		expect(queue.items.value.map((i) => i.text)).toEqual(["first", "second"])
		state.value = { status: "done", reason: "done" }
		await nextTick()
		expect(sendNow).toHaveBeenCalledWith("first")
		expect(queue.items.value.map((i) => i.text)).toEqual(["second"])
		state.value = { status: "done", reason: "done" }
		await nextTick()
		state.value = { status: "streaming", text: "", reasoning: "", tools: [], sources: [], notices: [], degraded: false }
		state.value = { status: "done", reason: "done" }
		await nextTick()
		expect(sendNow).toHaveBeenLastCalledWith("second")
	})
	it("lets a queued question be removed and pauses after an error", async () => {
		const state = ref<StreamState>({ status: "waiting" })
		const sendNow = vi.fn(async () => undefined)
		const queue = useSendQueue(state, sendNow)
		queue.add("a")
		queue.add("b")
		queue.remove(queue.items.value[0]!.id)
		state.value = { status: "error", kind: "internal", errorId: null }
		await nextTick()
		expect(sendNow).not.toHaveBeenCalled()
		expect(queue.items.value.map((i) => i.text)).toEqual(["b"])
	})
})
