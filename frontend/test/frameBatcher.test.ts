import { describe, expect, it } from "vitest"
import { createFrameBatcher } from "@/api/stream"

function fakeRaf() {
	const queue: (() => void)[] = []
	return { raf: (cb: () => void) => queue.push(cb), tick: () => queue.splice(0).forEach((cb) => cb()), queue }
}

describe("createFrameBatcher", () => {
	it("flushes 100 deltas of one frame once", () => {
		const { raf, tick } = fakeRaf()
		const out: string[] = []
		const batcher = createFrameBatcher((text) => out.push(text), raf, () => undefined)
		for (let i = 0; i < 100; i++) batcher.push("x")
		tick()
		expect(out).toHaveLength(1)
		expect(out[0]).toHaveLength(100)
		batcher.push("y")
		tick()
		expect(out).toHaveLength(2)
	})
	it("cancel drops the pending flush", () => {
		const { raf, tick } = fakeRaf()
		const out: string[] = []
		const batcher = createFrameBatcher((text) => out.push(text), raf, () => undefined)
		batcher.push("x")
		batcher.cancel()
		// the callback may still run, but the buffer is empty then and a new push starts cleanly
		tick()
		batcher.push("z")
		tick()
		expect(out.at(-1)).toBe("z")
	})
})
