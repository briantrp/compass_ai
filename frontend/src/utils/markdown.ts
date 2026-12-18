import type { SourceItem } from "@/types/chat"
import { docHrefToUrl } from "./links"

// Allow list, never a deny list. No `img`: a model output must not load foreign hosts (rule 16.7).
const ALLOWED_TAGS = [
	"p", "br", "strong", "em", "code", "pre", "ul", "ol", "li", "blockquote",
	"h1", "h2", "h3", "h4", "h5", "h6", "a", "table", "thead", "tbody", "tr", "th", "td", "hr",
]
const ALLOWED_ATTR = ["href", "title"]
const ALLOWED_URI_REGEXP = /^(?:https?:|mailto:|doc:|#compass-source-)/i
const FORBID_TAGS = ["img", "script", "style"]

export const SOURCE_PREFIX = "#compass-source-"

/** `[n]` becomes a link only if `n` is a readable source. Unknown numbers stay text (rule 18.10). */
export function linkSources(text: string, sources: SourceItem[]): string {
	const readable = new Set(sources.filter((s) => s.accessible).map((s) => s.n))
	if (readable.size === 0) return text
	return text.replace(/\[(\d{1,3})\](?!\()/g, (match, digits: string) =>
		readable.has(Number(digits)) ? `[[${digits}]](${SOURCE_PREFIX}${digits})` : match,
	)
}

/** `[x](doc:Sales Invoice/SINV-1)`: a DocType with a space would break the Markdown link, so the spaces are encoded. */
export function encodeDocLinks(text: string): string {
	return text.replace(/\]\((doc:[^)\n]*)\)/gi, (_match, href: string) => `](${href.replace(/ /g, "%20")})`)
}

let hooked = false

export async function renderMarkdown(text: string, sources: SourceItem[]): Promise<string> {
	// lazy chunks: the entry bundle stays small (PERF-03)
	const [{ marked }, purifyModule] = await Promise.all([import("marked"), import("dompurify")])
	const purify = purifyModule.default
	if (!hooked) {
		purify.addHook("afterSanitizeAttributes", (node) => {
			if (node.tagName !== "A") return
			const href = node.getAttribute("href") ?? ""
			if (href.startsWith(SOURCE_PREFIX)) return
			if (/^doc:/i.test(href)) {
				const url = docHrefToUrl(href)
				// an invalid record link loses its href and stays plain text
				if (url) node.setAttribute("href", url)
				else node.removeAttribute("href")
			}
			node.setAttribute("rel", "noopener noreferrer")
			node.setAttribute("target", "_blank")
		})
		hooked = true
	}
	const html = await marked.parse(encodeDocLinks(linkSources(text, sources)), { gfm: true, async: true })
	return decorateTables(purify.sanitize(html, { ALLOWED_TAGS, ALLOWED_ATTR, ALLOWED_URI_REGEXP, FORBID_TAGS }))
}

const NUMBER_CELL = /^[-+]?\s?[\d'’.,\s]+\s?(%|CHF|EUR|€|\$)?$/

/** Runs on already sanitised HTML: scroll wrapper for wide tables and right-aligned number cells. */
function decorateTables(html: string): string {
	if (!html.includes("<table")) return html
	const template = document.createElement("template")
	template.innerHTML = html
	for (const table of template.content.querySelectorAll("table")) {
		const wrap = document.createElement("div")
		wrap.className = "cp-table"
		table.replaceWith(wrap)
		wrap.append(table)
		for (const cell of table.querySelectorAll("td, th")) {
			const text = (cell.textContent ?? "").trim()
			if (text && /\d/.test(text) && NUMBER_CELL.test(text)) cell.classList.add("cp-num")
		}
	}
	return template.innerHTML
}
