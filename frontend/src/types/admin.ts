export interface Page<T> {
	items: T[]
	hasMore: boolean
}

export interface FieldInfo {
	fieldname: string
	label: string
	fieldtype: string
}

export type Flag = 0 | 1

export interface DocBase {
	name: string
	modified: string
}

export interface ProviderDoc extends DocBase {
	doctype: "Compass Provider"
	provider_name: string
	kind: "chat" | "embedding"
	base_url: string
	model: string
	/** The server sends the placeholder `*****` for a stored key, never the key itself. */
	api_key?: string
	price_in_per_1m: number
	price_out_per_1m: number
	allow_private_address: Flag
	approved_address: string
	last_test_ok: Flag
	last_test_at: string | null
	last_test_error_kind: string
	embedding_dimension: number
}

export interface ProviderRow {
	name: string
	provider_name: string
	kind: "chat" | "embedding"
	model: string
	last_test_ok: Flag
	last_test_at: string | null
	last_test_error_kind: string
}

export interface AppAccessRow {
	name?: string
	app: string
	rag_enabled: Flag
	records_enabled: Flag
}

export interface SummaryRow {
	name?: string
	document_type: string
}

export interface FieldBlockRow {
	name?: string
	document_type: string
	fieldname: string
}

export interface ToolOverrideRow {
	name?: string
	tool_key: string
	enabled: Flag
}

export interface SettingsDoc extends DocBase {
	doctype: "Compass Settings"
	enabled: Flag
	chat_provider: string | null
	embedding_provider: string | null
	retention_days: number
	audit_retention_days: number
	daily_token_limit: number
	redact_payment_cards?: Flag
	redact_ibans?: Flag
	write_actions_enabled?: Flag
	apps: AppAccessRow[]
	summary_doctypes: SummaryRow[]
	field_blocks: FieldBlockRow[]
	tool_overrides: ToolOverrideRow[]
	index_signature: string | null
	rag_state: "off" | "unavailable" | "needs_reindex" | "reindexing" | "ready"
}

export interface SkillDoc extends DocBase {
	doctype: "Compass Skill"
	skill_name: string
	description: string
	instructions: string
	origin: "manual" | "hook"
	owner?: string
}

export interface SkillRow {
	name: string
	skill_name: string
	description: string
	origin: "manual" | "hook"
	owner: string
}

export type TestErrorKind =
	| "address_not_allowed"
	| "dns"
	| "timeout"
	| "auth"
	| "http_4xx"
	| "http_5xx"
	| "bad_response"
	| "too_large"

export interface TestResult {
	ok: boolean
	error_kind: TestErrorKind | null
	latency_ms: number
	dimension: number | null
	needs_reindex: boolean
}

export interface AppInfo {
	app: string
	title: string
	installed: boolean
	rag_enabled: boolean
	records_enabled: boolean
}

export interface ToolInfo {
	key: string
	kind: string
	origin: string
	name: string
	description: string
	enabled: boolean
	state: "ok" | "unsupported"
}

export interface ReindexStatus {
	rag_state: SettingsDoc["rag_state"]
	index_signature: string | null
}

export interface AuditEventRow {
	name: string
	action: string
	entity: string
	entity_id: string
	user: string
	timestamp: string
	details: Record<string, unknown>
}

/** Empty string: not filtered. Dates are YYYY-MM-DD, both inclusive. */
export interface AuditFilters {
	action: string
	user: string
	entity: string
	from_date: string
	to_date: string
}

export type Period = "today" | "7d" | "30d"

export interface OpsData {
	rag_state: string
	/** `last_test_ok` null: not tested since the last change. `kind` empty: the provider was deleted. */
	providers: { provider: string; kind: string; last_test_ok: boolean | null; errors_today: number; errors_period: number }[]
	tools: { tool: string; errors_today: number; errors_period: number }[]
	index: {
		app: string
		doctype: string
		pending: number
		failed: number
		last_synced_at: string | null
		last_error_kind: string | null
	}[]
	usage: { date: string; tokens_in: number; tokens_out: number; cost: number; errors: number }[]
}

export function isObj(value: unknown): value is Record<string, unknown> {
	return typeof value === "object" && value !== null && !Array.isArray(value)
}

/** Shallow guard: the server owns the schema, we only check that the document is one. */
export function parseDoc<T extends DocBase>(doctype: string) {
	return (raw: unknown): T | null => {
		if (!isObj(raw) || raw.doctype !== doctype) return null
		if (typeof raw.name !== "string" || typeof raw.modified !== "string") return null
		return raw as unknown as T
	}
}
