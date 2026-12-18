/** Translate a literal source text. Never build a sentence from parts (rule 14.3). */
export function __(text: string, args: readonly (string | number)[] = []): string {
	const found = window.translatedMessages?.[text] ?? window.frappe?._messages?.[text] ?? text
	return found.replace(/\{(\d+)\}/g, (match, index: string) => {
		const value = args[Number(index)]
		return value === undefined ? match : String(value)
	})
}
