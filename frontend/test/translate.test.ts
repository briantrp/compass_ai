import { afterEach, describe, expect, it } from "vitest"
import { __ } from "@/i18n/translate"

afterEach(() => {
	delete window.translatedMessages
	delete window.frappe
})

describe("__", () => {
	it("falls back to the source text", () => {
		expect(__("Hello")).toBe("Hello")
	})
	it("prefers translatedMessages over frappe._messages", () => {
		window.translatedMessages = { Hello: "Hallo" }
		window.frappe = { _messages: { Hello: "Servus" } }
		expect(__("Hello")).toBe("Hallo")
		delete window.translatedMessages
		expect(__("Hello")).toBe("Servus")
	})
	it("replaces placeholders in order and keeps unknown ones", () => {
		expect(__("{0} of {1}", [1, "two"])).toBe("1 of two")
		expect(__("{0} and {2}", ["a"])).toBe("a and {2}")
	})
})
