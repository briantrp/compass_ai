export type AiState = "active" | "off_disabled" | "off_no_provider" | "off_untested"

export type RagState =
	| "on"
	| "off_ai"
	| "off_no_vector"
	| "off_stale_index"
	| "reindexing"
	| "off_no_embedding"
	| "off_no_app"

export interface BootData {
	access: { user: boolean; admin: boolean; builder: boolean }
	ai_state: AiState
	rag: RagState
	can_chat: boolean
	bubble_allowed: boolean
	max_message_chars: number
	provider: { label: string; model: string; host: string } | null
	data_kinds: string[]
	summary_blocked_doctypes: string[]
	limit: { used: number; max: number; resets_at: string } | null
	/** Active chat providers the user may pick (the list is empty without a working provider). */
	chat_providers: { name: string; label: string; model: string }[]
	/** Compass and its write switch are on: proposals can be approved. */
	writes_enabled: boolean
}

export interface BootTransport {
	csrf_token: string
	site_name: string
	socketio_port: number | null
	lang: string
	/** Only the page sends it; the desk does not need it for the greeting. */
	first_name?: string
}

/** The part of `frappe.realtime` the desk panel uses; the desk owns the one socket. */
export interface DeskRealtime {
	on(event: string, handler: (payload: unknown) => void): void
	off(event: string, handler?: (payload: unknown) => void): void
	socket?: { on(event: string, handler: () => void): void; off(event: string, handler: () => void): void }
}

declare global {
	interface Window {
		__COMPASS_BOOT__?: unknown
		compassBubble?: {
			mount: (host: HTMLElement, options: never) => Promise<unknown>
			openSummary: (options: never) => Promise<unknown>
		}
		translatedMessages?: Record<string, string>
		csrf_token?: string
		frappe?: {
			_messages?: Record<string, string>
			csrf_token?: string
			boot?: Record<string, unknown>
			realtime?: DeskRealtime
		}
	}
}
