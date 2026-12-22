import type { AiState, BootData, BootTransport, RagState } from "@/types/boot"

export type BootResult =
	| { status: "ready"; boot: BootData; transport: BootTransport }
	| { status: "failed"; transport: BootTransport | null }

const AI_STATES: readonly string[] = ["active", "off_disabled", "off_no_provider", "off_untested"]
const RAG_STATES: readonly string[] = [
	"on",
	"off_ai",
	"off_no_vector",
	"off_stale_index",
	"reindexing",
	"off_no_embedding",
	"off_no_app",
]

type Obj = Record<string, unknown>

function isObj(value: unknown): value is Obj {
	return typeof value === "object" && value !== null && !Array.isArray(value)
}

function isStrings(value: unknown): value is string[] {
	return Array.isArray(value) && value.every((v) => typeof v === "string")
}

function parseAccess(raw: unknown): BootData["access"] | null {
	if (!isObj(raw)) return null
	const { user, admin, builder } = raw
	if (typeof user !== "boolean" || typeof admin !== "boolean" || typeof builder !== "boolean") return null
	return { user, admin, builder }
}

function parseProvider(raw: unknown): { ok: boolean; value: BootData["provider"] } {
	if (raw === null) return { ok: true, value: null }
	if (!isObj(raw)) return { ok: false, value: null }
	const { label, model, host } = raw
	if (typeof label !== "string" || typeof model !== "string" || typeof host !== "string") {
		return { ok: false, value: null }
	}
	return { ok: true, value: { label, model, host } }
}

function parseLimit(raw: unknown): { ok: boolean; value: BootData["limit"] } {
	if (raw === null) return { ok: true, value: null }
	if (!isObj(raw)) return { ok: false, value: null }
	const { used, max, resets_at } = raw
	if (typeof used !== "number" || typeof max !== "number" || typeof resets_at !== "string") {
		return { ok: false, value: null }
	}
	return { ok: true, value: { used, max, resets_at } }
}

function parseChatProviders(raw: unknown): BootData["chat_providers"] {
	if (!Array.isArray(raw)) return []
	return raw.flatMap((item) =>
		isObj(item) && typeof item.name === "string" && typeof item.label === "string" && typeof item.model === "string"
			? [{ name: item.name, label: item.label, model: item.model }]
			: [],
	)
}

export function parseBootData(raw: unknown): BootData | null {
	if (!isObj(raw)) return null
	const access = parseAccess(raw.access)
	const provider = parseProvider(raw.provider)
	const limit = parseLimit(raw.limit)
	const { ai_state, rag, can_chat, bubble_allowed, max_message_chars, data_kinds, summary_blocked_doctypes } = raw
	if (!access || !provider.ok || !limit.ok) return null
	if (typeof ai_state !== "string" || !AI_STATES.includes(ai_state)) return null
	if (typeof rag !== "string" || !RAG_STATES.includes(rag)) return null
	if (typeof can_chat !== "boolean" || typeof bubble_allowed !== "boolean") return null
	if (typeof max_message_chars !== "number") return null
	if (!isStrings(data_kinds) || !isStrings(summary_blocked_doctypes)) return null
	return {
		access,
		// the guards above narrow to the literal unions
		ai_state: ai_state as AiState,
		rag: rag as RagState,
		can_chat,
		bubble_allowed,
		max_message_chars,
		provider: provider.value,
		data_kinds,
		summary_blocked_doctypes,
		limit: limit.value,
		chat_providers: parseChatProviders(raw.chat_providers),
		// only a hint for the card: without it the server still refuses the approval
		writes_enabled: raw.writes_enabled !== false,
	}
}

export function parseTransport(raw: unknown): BootTransport | null {
	if (!isObj(raw)) return null
	const { csrf_token, site_name, socketio_port, lang, first_name } = raw
	if (typeof csrf_token !== "string" || typeof site_name !== "string" || typeof lang !== "string") return null
	if (socketio_port !== null && socketio_port !== undefined && typeof socketio_port !== "number") return null
	return {
		csrf_token,
		site_name,
		socketio_port: socketio_port ?? null,
		lang,
		...(typeof first_name === "string" ? { first_name } : {}),
	}
}

export function readBoot(raw: unknown): BootResult {
	if (!isObj(raw)) return { status: "failed", transport: null }
	const transport = parseTransport(raw.transport)
	const boot = parseBootData(raw.boot)
	if (!transport || !boot) return { status: "failed", transport }
	return { status: "ready", boot, transport }
}
