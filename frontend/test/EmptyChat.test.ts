import { mount } from "@vue/test-utils"
import { describe, expect, it } from "vitest"
import EmptyChat from "@/chat/components/EmptyChat.vue"
import SuggestionChips from "@/chat/components/SuggestionChips.vue"
import { parseTransport } from "@/boot"

describe("start view", () => {
	it("greets by first name, or generically without one", () => {
		expect(mount(EmptyChat, { props: { name: "Kim" } }).get("h2").text()).toBe("Hello, Kim")
		expect(mount(EmptyChat, { props: { name: "" } }).get("h2").text()).toBe("Hello")
	})
	it("offers three suggestions that emit their text", async () => {
		const w = mount(SuggestionChips)
		const buttons = w.findAll("button")
		expect(buttons).toHaveLength(3)
		await buttons[0]!.trigger("click")
		expect(w.emitted("pick")).toEqual([["What can you do?"]])
	})
	it("reads the optional first name from the transport", () => {
		const base = { csrf_token: "t", site_name: "s", socketio_port: null, lang: "en" }
		expect(parseTransport({ ...base, first_name: "Kim" })?.first_name).toBe("Kim")
		expect(parseTransport(base)).toEqual(base)
	})
})
