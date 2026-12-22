import { __ } from "@/i18n/translate"

// Literal calls so the extractor finds them. An action without a label is shown as its code.
const labels = (): Record<string, string> => ({
	SETTINGS_CHANGED: __("Settings changed"),
	PROVIDER_CHANGED: __("Provider changed"),
	PROVIDER_PRIVATE_ADDRESS_APPROVED: __("Private address approved"),
	FIELD_BLOCK_CHANGED: __("Blocked fields changed"),
	APP_RAG_TOGGLED: __("Search per app switched"),
	APP_RECORDS_TOGGLED: __("Record access per app switched"),
	SUMMARY_DOCTYPE_TOGGLED: __("Summary type switched"),
	TOOL_ENABLED_CHANGED: __("Tool or skill switched"),
	RETENTION_CHANGED: __("Retention changed"),
	RESTRICTION_CHANGED: __("Restriction changed"),
	TOOL_ACTION_PROPOSED: __("Change proposed"),
	TOOL_ACTION_APPROVED: __("Change approved"),
	TOOL_ACTION_REJECTED: __("Change rejected"),
	TOOL_ACTION_EXECUTED: __("Change carried out"),
	TOOL_ACTION_FAILED: __("Change failed"),
	TOOL_ACTION_EXPIRED: __("Change expired"),
	AGENT_CREATED: __("Agent created"),
	AGENT_CHANGED: __("Agent changed"),
	AGENT_DELETED: __("Agent deleted"),
	AGENT_STOPPED: __("Agent stopped"),
	AGENT_RUN_STARTED: __("Agent run started"),
	AGENT_RUN_FINISHED: __("Agent run finished"),
})

export const actionLabel = (action: string): string => labels()[action] ?? action

export const actionOptions = [
	{ label: __("All"), value: "" },
	...Object.entries(labels()).map(([value, label]) => ({ label, value })),
]
