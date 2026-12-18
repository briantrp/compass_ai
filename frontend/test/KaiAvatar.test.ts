import { readFileSync } from "node:fs"
import { resolve } from "node:path"
import { mount } from "@vue/test-utils"
import { describe, expect, it } from "vitest"
import KaiAvatar from "@/components/kai/KaiAvatar.vue"
import { kaiStateFor } from "@/components/kai/kaiState"
import { emptyStreaming } from "@/api/stream"

describe("kaiStateFor", () => {
	it("maps the stream to idle, thinking and speaking", () => {
		expect(kaiStateFor({ status: "idle" })).toBe("idle")
		expect(kaiStateFor({ status: "waiting" })).toBe("thinking")
		expect(kaiStateFor(emptyStreaming())).toBe("thinking")
		expect(kaiStateFor({ ...emptyStreaming(), text: "Hi" })).toBe("speaking")
		expect(kaiStateFor({ status: "done", reason: "done" })).toBe("idle")
		expect(kaiStateFor({ status: "stopped" })).toBe("idle")
	})
})

describe("KaiAvatar", () => {
	it("is hidden from screen readers and carries the state class", () => {
		const wrapper = mount(KaiAvatar, { props: { state: "speaking", size: "lg" } })
		expect(wrapper.attributes("aria-hidden")).toBe("true")
		expect(wrapper.classes()).toContain("kai-speaking")
		expect(wrapper.attributes("width")).toBe("96")
		expect(mount(KaiAvatar, { props: { state: "idle", size: "sm" } }).attributes("width")).toBe("32")
	})
	it("draws the same face every time", () => {
		const a = mount(KaiAvatar, { props: { state: "idle", size: "sm" } }).find("path").attributes("d")
		const b = mount(KaiAvatar, { props: { state: "thinking", size: "sm" } }).find("path").attributes("d")
		expect(a).toBe(b)
	})
	it("stops all motion under reduced motion", () => {
		const css = readFileSync(resolve(process.cwd(), "src/components/kai/kai.css"), "utf8")
		expect(css).toMatch(/prefers-reduced-motion:\s*reduce\)\{\.kai \*\{animation:none!important\}/)
	})
})
