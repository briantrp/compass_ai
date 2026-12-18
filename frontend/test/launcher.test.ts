import { afterEach, describe, expect, it } from "vitest"
import { launcher } from "./launcher-module"

const key = (over: Partial<KeyboardEvent>) => ({
	ctrlKey: false, metaKey: false, shiftKey: false, altKey: false, key: "", ...over,
})

const allowed = { bubble_allowed: true, assets: { bubble_js: "/a/b.js", bubble_css: [], fonts_css: "", preload: [] } }

function setBoot(compass: unknown): void {
	window.frappe = { boot: { compass } } as unknown as Window["frappe"]
}

afterEach(() => {
	document.body.innerHTML = ""
	delete (window as { compassLauncher?: unknown }).compassLauncher
	delete window.frappe
})

describe("launcher", () => {
	it("renders the button only with bubble_allowed", () => {
		setBoot({ bubble_allowed: false })
		expect(launcher.init()).toBeNull()
		expect(document.querySelector("compass-launcher")).toBeNull()
		setBoot(allowed)
		const el = launcher.init()
		expect(el?.shadowRoot?.querySelector("button.bubble")).not.toBeNull()
	})

	it("shouldRender needs the flag and a bundle url", () => {
		expect(launcher.shouldRender(null)).toBe(false)
		expect(launcher.shouldRender({ bubble_allowed: true })).toBe(false)
		expect(launcher.shouldRender(allowed)).toBe(true)
	})

	it("recognises ctrl or cmd plus shift plus K", () => {
		expect(launcher.isToggleKey(key({ ctrlKey: true, shiftKey: true, key: "K" }))).toBe(true)
		expect(launcher.isToggleKey(key({ metaKey: true, shiftKey: true, key: "k" }))).toBe(true)
		expect(launcher.isToggleKey(key({ ctrlKey: true, key: "k" }))).toBe(false)
		expect(launcher.isToggleKey(key({ ctrlKey: true, shiftKey: true, altKey: true, key: "k" }))).toBe(false)
	})

	it("is full width below 640 px and a 600 px floating card above", () => {
		expect(launcher.panelLayout(500)).toEqual({ width: 500, mobile: true })
		expect(launcher.panelLayout(639).mobile).toBe(true)
		expect(launcher.panelLayout(640)).toEqual({ width: 600, mobile: false })
	})

	it("puts the round button at the bottom right and shows a close icon while open", () => {
		setBoot(allowed)
		const el = launcher.init() as HTMLElement
		const style = el.shadowRoot!.querySelector("style")!.textContent ?? ""
		expect(style).toMatch(/\.bubble \{[^}]*right: 20px/)
		expect(style).not.toMatch(/\.bubble \{[^}]*left:/)
		expect(el.shadowRoot!.querySelectorAll("button.bubble svg")).toHaveLength(2)
	})

	it("toggles by shortcut and sets inert and the dialog role", async () => {
		setBoot({ ...allowed, assets: { ...allowed.assets, bubble_js: "data:text/javascript,0" } })
		const el = launcher.init() as HTMLElement
		const panel = el.shadowRoot!.querySelector(".panel")!
		expect(panel.getAttribute("role")).toBe("dialog")
		expect(panel.hasAttribute("inert")).toBe(true)
		document.dispatchEvent(new KeyboardEvent("keydown", { key: "k", ctrlKey: true, shiftKey: true }))
		expect(panel.hasAttribute("inert")).toBe(false)
		panel.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }))
		expect(panel.hasAttribute("inert")).toBe(true)
	})
})
