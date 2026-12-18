/** `host:port` in lower case with the explicit default port. Must match the server (P10). */
export function normalizeAddress(url: string): string | null {
	let parsed: URL
	try {
		parsed = new URL(url)
	} catch {
		return null
	}
	if (parsed.protocol !== "https:" && parsed.protocol !== "http:") return null
	if (!parsed.hostname) return null
	const port = parsed.port || (parsed.protocol === "https:" ? "443" : "80")
	return `${parsed.hostname.toLowerCase()}:${port}`
}
