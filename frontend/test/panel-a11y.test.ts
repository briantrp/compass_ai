import axe from "axe-core"
import { afterEach, describe, expect, it } from "vitest"
import { launcher } from "./launcher-module"

const compass = { bubble_allowed: true, assets: { bubble_js: "data:text/javascript,0", bubble_css: [], fonts_css: "", preload: [] } }

afterEach(() => {
	document.body.innerHTML = ""
	delete (window as { compassLauncher?: unknown }).compassLauncher
	delete window.frappe
})

describe("panel accessibility", () => {
	it("has no axe violations open or closed and moves focus in and back", async () => {
		window.frappe = { boot: { compass } } as unknown as Window["frappe"]
		const el = launcher.init() as HTMLElement
		const root = el.shadowRoot!
		const button = root.querySelector<HTMLButtonElement>("button.bubble")!
		const closed = await axe.run(el, { rules: { region: { enabled: false } } })
		expect(closed.violations).toEqual([])
		button.click()
		const panel = root.querySelector<HTMLElement>(".panel")!
		expect(root.activeElement === panel || panel.contains(root.activeElement)).toBe(true)
		const open = await axe.run(el, { rules: { region: { enabled: false } } })
		expect(open.violations).toEqual([])
		panel.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }))
		expect(root.activeElement).toBe(button)
	})
})
