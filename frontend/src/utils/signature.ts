/** `<provider>|<model>|<dimension>`; `null` while the dimension is unknown (provider untested). */
export function reindexSignature(provider: string, model: string, dimension: number | null): string | null {
	if (dimension === null || dimension <= 0) return null
	return `${provider}|${model}|${dimension}`
}
