import type { BootState } from "@/composables/useBoot"

export type RouteKind = "chat" | "settings" | "skills"

export type GateReason =
	| "boot_failed"
	| "no_role"
	| "no_admin_role"
	| "no_skill_role"
	| "off_disabled"
	| "off_no_provider"
	| "off_untested"

/** Comfort only. Every server method checks permissions itself (DD section 7). */
export function gateFor(kind: RouteKind, state: BootState): GateReason | null {
	if (state.status === "failed") return "boot_failed"
	// no verdict until the boot is known, the page shows its own skeleton
	if (state.status === "loading") return null
	const { access, ai_state } = state.boot
	if (kind === "chat") {
		if (!access.user) return "no_role"
		return ai_state === "active" ? null : (ai_state as GateReason)
	}
	if (kind === "settings") return access.admin ? null : "no_admin_role"
	return access.admin || access.builder ? null : "no_skill_role"
}
