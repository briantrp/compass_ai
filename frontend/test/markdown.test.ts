import { describe, expect, it } from "vitest"
import { linkSources, renderMarkdown } from "@/utils/markdown"
import { docUrl } from "@/utils/links"
import { hidden, readable } from "./chat-helpers"

describe("renderMarkdown", () => {
	it("keeps script, foreign images and javascript links inert", async () => {
		const html = await renderMarkdown(
			'<script>alert(1)</script>\n\n![x](https://evil.example/a.png)\n\n[go](javascript:alert(1))\n\n<img src="https://evil.example/b.png" onerror="alert(1)">',
			[],
		)
		expect(html).not.toContain("<script")
		expect(html).not.toContain("<img")
		expect(html).not.toContain("javascript:")
		expect(html).not.toContain("onerror")
	})
	it("gives links rel and target", async () => {
		const html = await renderMarkdown("[doc](https://example.com/x)", [])
		expect(html).toContain('rel="noopener noreferrer"')
		expect(html).toContain('target="_blank"')
	})
	it("links [n] only for readable sources", async () => {
		const html = await renderMarkdown("See [1] and [2] and [7].", [readable, hidden])
		expect(html).toContain('href="#compass-source-1"')
		expect(html).not.toContain("compass-source-2")
		expect(html).not.toContain("compass-source-7")
		expect(html).toContain("[7]")
	})
	it("renders basic markdown", async () => {
		const html = await renderMarkdown("**bold**\n\n- a\n- b", [])
		expect(html).toContain("<strong>bold</strong>")
		expect(html).toContain("<li>")
	})
})

describe("linkSources / docUrl", () => {
	it("leaves existing markdown links alone", () => {
		expect(linkSources("[1](https://x.y)", [readable])).toBe("[1](https://x.y)")
	})
	it("builds a desk url with slug and encoded name", () => {
		expect(docUrl("Sales Invoice", "SINV 0/1")).toBe("/desk/sales-invoice/SINV%200%2F1")
	})
})

describe("record links written by Kai (doc: scheme)", () => {
	const render = async (text: string) => {
		const { renderMarkdown } = await import("@/utils/markdown")
		return renderMarkdown(text, [])
	}
	it("turns doc: links into desk links, also inside table cells", async () => {
		const html = await render(
			"[Muster AG](doc:Customer/Muster%20AG)\n\n| Kunde | Betrag |\n|---|---|\n| [SAL-ORD-2026-00001](doc:Sales%20Order/SAL-ORD-2026-00001) | 1'250.50 |\n",
		)
		expect(html).toContain('href="/desk/customer/Muster%20AG"')
		expect(html).toContain('href="/desk/sales-order/SAL-ORD-2026-00001"')
		expect(html).toContain('target="_blank"')
		expect(html).toContain('rel="noopener noreferrer"')
		expect(html).toContain('class="cp-table"')
		expect(html).toMatch(/<td class="cp-num">1'250\.50<\/td>/)
	})
	it("drops doc: links that do not fit the pattern and keeps other schemes blocked", async () => {
		const bad = await render("[x](doc:../etc/passwd) [y](doc:Customer) [z](doc:Cust%ZZ/a) [j](javascript:alert(1))")
		expect(bad).not.toContain("href")
	})
})

describe("doc links with a DocType that has a space", () => {
	it("opens the desk page of Sales Invoice", async () => {
		const html = await renderMarkdown("1. Check [SINV-1](doc:Sales Invoice/SINV-0001) today", [])
		expect(html).toContain('href="/desk/sales-invoice/SINV-0001"')
	})
})
