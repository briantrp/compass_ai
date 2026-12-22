import type { BootData } from "@/types/boot"

export const validBoot: BootData = {
	access: { user: true, admin: false, builder: false },
	ai_state: "active",
	rag: "on",
	can_chat: true,
	bubble_allowed: true,
	max_message_chars: 4000,
	provider: { label: "P", model: "m", host: "h" },
	data_kinds: ["a"],
	summary_blocked_doctypes: [],
	limit: null,
	writes_enabled: true,
	chat_providers: [],
}
