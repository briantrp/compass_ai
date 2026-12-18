import { beforeEach, describe, expect, it, vi } from "vitest"
import { resetThemeForTests, resolveTheme, useTheme } from "@/composables/useTheme"

beforeEach(() => {
	localStorage.clear()
	resetThemeForTests()
	vi.restoreAllMocks()
})

describe("resolveTheme", () => {
	it("prefers a stored choice over the system", () => {
		expect(resolveTheme("light", true)).toBe("light")
		expect(resolveTheme("dark", false)).toBe("dark")
	})
	it("falls back to the system on junk or nothing", () => {
		expect(resolveTheme(null, true)).toBe("dark")
		expect(resolveTheme("x", false)).toBe("light")
	})
})

describe("useTheme", () => {
	it("sets data-theme and stores the toggle", () => {
		localStorage.setItem("compass:theme", "dark")
		const { theme, toggle } = useTheme()
		expect(document.documentElement.getAttribute("data-theme")).toBe("dark")
		toggle()
		expect(theme.value).toBe("light")
		expect(localStorage.getItem("compass:theme")).toBe("light")
	})
	it("survives blocked storage", () => {
		vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
			throw new Error("blocked")
		})
		vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
			throw new Error("blocked")
		})
		const { theme, toggle } = useTheme()
		expect(theme.value).toBe("light")
		expect(() => toggle()).not.toThrow()
		expect(theme.value).toBe("dark")
	})
})
