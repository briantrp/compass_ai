export function upsertRow<T extends { key: string }>(rows: readonly T[], row: T): T[] {
	const found = rows.some((r) => r.key === row.key)
	return found ? rows.map((r) => (r.key === row.key ? row : r)) : [...rows, row]
}

export function removeRow<T extends { key: string }>(rows: readonly T[], key: string): T[] {
	return rows.filter((r) => r.key !== key)
}

export function toolKey(kind: string, app: string, name: string): string {
	return `${kind}:${app}:${name}`
}

export function originOf(key: string): { kind: string; app: string; name: string } | null {
	const [kind, app, ...rest] = key.split(":")
	const name = rest.join(":")
	if (!kind || !app || !name) return null
	return { kind, app, name }
}
