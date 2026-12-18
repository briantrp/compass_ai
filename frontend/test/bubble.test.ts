import { describe, expect, it, vi } from "vitest"

vi.mock("@/views/ChatPanel.vue", () => ({
	default: {
		name: "ChatPanelStub",
		props: ["transport", "context"],
		emits: ["close", "navigate"],
		render: () => null,
	},
}))
vi.mock("@/styles/panel.css?inline", () => ({ default: ":host{color:red}" }))

import { mount } from "@/bubble"

describe("bubble.mount", () => {
	it("puts styles in the shadow root and follows data-theme", async () => {
		document.documentElement.setAttribute("data-theme", "dark")
		const host = document.createElement("div")
		document.body.append(host)
		const handle = await mount(host, { styles: [":host{margin:0}"], context: null, onClose() {}, onNavigate() {} })
		const root = host.shadowRoot!
		const sheets = root.adoptedStyleSheets?.length ?? root.querySelectorAll("style").length
		expect(sheets).toBe(2)
		expect(host.getAttribute("data-theme")).toBe("dark")
		document.documentElement.setAttribute("data-theme", "light")
		await Promise.resolve()
		await new Promise((r) => setTimeout(r))
		expect(host.getAttribute("data-theme")).toBe("light")
		// fonts live in the document head, never in the shadow root
		expect(root.innerHTML).not.toContain("@font-face")
		handle.unmount()
		document.documentElement.removeAttribute("data-theme")
	})
})
