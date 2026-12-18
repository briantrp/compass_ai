/** `/desk/<slug>/<name>`: the slug is the lower-cased doctype with dashes (pattern `frappe/utils/data.py:2141`). */
export function docUrl(doctype: string, name: string): string {
	const slug = doctype.trim().toLowerCase().replace(/\s+/g, "-")
	return `/desk/${encodeURIComponent(slug)}/${encodeURIComponent(name)}`
}

const DOCTYPE_PATTERN = /^[A-Za-z][A-Za-z0-9 _-]{0,139}$/
const MAX_DOC_NAME = 255

/**
 * `doc:Sales%20Order/SAL-ORD-1` (written by Kai) becomes a desk URL. Anything that does not fit the
 * pattern gives null and the link is dropped. The link only opens the desk page: Frappe checks the rights there.
 */
export function docHrefToUrl(href: string): string | null {
	if (!/^doc:/i.test(href)) return null
	const rest = href.slice(4)
	const slash = rest.indexOf("/")
	if (slash < 1) return null
	try {
		const doctype = decodeURIComponent(rest.slice(0, slash))
		const name = decodeURIComponent(rest.slice(slash + 1))
		if (!DOCTYPE_PATTERN.test(doctype) || !name || name.length > MAX_DOC_NAME) return null
		return docUrl(doctype, name)
	} catch {
		// malformed percent encoding
		return null
	}
}
