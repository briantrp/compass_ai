import { __ } from "@/i18n/translate"
import type { ErrorKind } from "@/types/chat"

export type ErrorCode =
	| "permission"
	| "session_expired"
	| "network"
	| "unknown"
	| "ai_off"
	| "no_provider"
	| "limit_reached"
	| "answer_running"
	| "no_confirmation"
	| "context_lost"
	| "too_long"
	| "empty"
	| "not_enabled"
	| "unsupported"
	| "address_changed"
	| "stale_signature"

export interface ApiError {
	code: ErrorCode
	message: string
	status: number
}

const SHORT_CODES: readonly ErrorCode[] = [
	"ai_off",
	"no_provider",
	"limit_reached",
	"answer_running",
	"no_confirmation",
	"context_lost",
	"too_long",
	"empty",
	"not_enabled",
	"unsupported",
	"address_changed",
	"stale_signature",
]

type Obj = Record<string, unknown>

function isObj(value: unknown): value is Obj {
	return typeof value === "object" && value !== null
}

/** Frappe puts the server message into `messages` or `exception`; never show the traceback. */
function serverMessage(error: Obj): string {
	const messages = error.messages
	if (Array.isArray(messages) && typeof messages[0] === "string") return stripTags(messages[0])
	if (typeof error.message === "string") return stripTags(error.message)
	return ""
}

function stripTags(text: string): string {
	return text.replace(/<[^>]*>/g, "").trim()
}

function statusOf(error: Obj): number {
	const response = error.response
	if (isObj(response) && typeof response.status === "number") return response.status
	return typeof error.status === "number" ? error.status : 0
}

export function toApiError(error: unknown): ApiError {
	if (!isObj(error)) return { code: "unknown", message: "", status: 0 }
	const status = statusOf(error)
	const message = serverMessage(error)
	if (status === 0) return { code: "network", message, status }
	if (status === 401 || (status === 403 && /csrf/i.test(message))) {
		return { code: "session_expired", message, status }
	}
	if (status === 403) return { code: "permission", message, status }
	if (status === 417) {
		const head = message.split(/[\s:]/, 1)[0] ?? ""
		const code = SHORT_CODES.find((c) => c === head)
		if (code) return { code, message: message.slice(head.length).replace(/^[\s:]+/, ""), status }
	}
	return { code: "unknown", message, status }
}

/** Texts for the chat. Every `__` argument is a literal so the extractor finds it (rule 14.3). */
export function errorKindText(kind: ErrorKind, errorId: string | null = null): string {
	switch (kind) {
		case "auth":
			return __("The AI provider rejected the credentials. Ask a Compass admin to check the provider.")
		case "timeout":
			return __("The AI provider did not answer in time. Try again.")
		case "rate_limit":
			return __("The AI provider is busy. Try again in a moment.")
		case "context_length":
			return __("The conversation is too long for the model. Start a new conversation.")
		case "content_filter":
			return __("The AI provider declined to answer this request.")
		case "unreachable":
		case "bad_response":
			return __("The AI provider could not be reached.")
		case "egress_blocked":
			return __("The provider address is not allowed. A Compass admin must approve it.")
		case "budget":
			return __("Your daily AI limit is reached. It resets tomorrow.")
		case "ai_off":
			return __("AI is off.")
		case "interrupted":
			return __("The answer was interrupted. Try again.")
		case "empty_answer":
			return __("Kai gave no answer. Please try again.")
		default:
			return __("Something went wrong. Error id: {0}.", [errorId ?? "-"])
	}
}

/** Text for a failed API call such as `send_message` (417 codes from DD section 6). */
export function apiErrorText(error: ApiError): string {
	switch (error.code) {
		case "ai_off":
		case "no_provider":
			return __("AI is off.")
		case "limit_reached":
			return __("Your daily AI limit is reached. It resets tomorrow.")
		case "no_confirmation":
			return __("No tools need confirmation yet.")
		case "answer_running":
			return __("Kai is still answering. Wait for the answer or stop it.")
		case "context_lost":
			return __("This document is no longer available as context.")
		case "too_long":
			return __("The message is too long.")
		case "empty":
			return __("Message is empty.")
		case "permission":
			return __("You are not allowed to do this.")
		case "network":
			return __("Connection lost. Check your network and try again.")
		default:
			return __("Something went wrong. Error id: {0}.", ["-"])
	}
}
