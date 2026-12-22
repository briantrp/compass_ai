import { mount, flushPromises, type VueWrapper } from "@vue/test-utils"
import { RouterView, createMemoryHistory, createRouter } from "vue-router"
import type { Component } from "vue"
import { BOOT_KEY, type BootState } from "@/composables/useBoot"
import type { BootData } from "@/types/boot"
import type { SettingsDoc } from "@/types/admin"
import { ref } from "vue"

export function bootData(access: Partial<BootData["access"]> = {}): BootData {
	return {
		access: { user: true, admin: true, builder: false, ...access },
		ai_state: "active",
		rag: "off_no_app",
		can_chat: true,
		bubble_allowed: true,
		max_message_chars: 4000,
		provider: null,
		data_kinds: ["messages", "documents"],
		summary_blocked_doctypes: [],
		limit: null,
		chat_providers: [],
		writes_enabled: true,
	}
}

export async function mountAt(
	component: Component,
	path = "/",
	routePath = "/:pathMatch(.*)*",
	access: Partial<BootData["access"]> = {},
): Promise<VueWrapper> {
	const router = createRouter({
		history: createMemoryHistory(),
		routes: [{ path: routePath, component }],
	})
	await router.push(path)
	const state = ref<BootState>({ status: "ready", boot: bootData(access) })
	const wrapper = mount(RouterView, {
		global: { plugins: [router], provide: { [BOOT_KEY as symbol]: state } },
		attachTo: document.body,
	})
	await flushPromises()
	return wrapper
}

export function settingsDoc(patch: Partial<SettingsDoc> = {}): SettingsDoc {
	return {
		doctype: "Compass Settings",
		name: "Compass Settings",
		modified: "2026-12-18 10:00:00",
		enabled: 1,
		chat_provider: null,
		embedding_provider: null,
		retention_days: 90,
		audit_retention_days: 365,
		daily_token_limit: 200000,
		apps: [],
		summary_doctypes: [],
		field_blocks: [],
		tool_overrides: [],
		index_signature: null,
		rag_state: "off",
		...patch,
	}
}

export const ok = <T>(data: T) => ({ ok: true as const, data })
export const fail = (status = 417, message = "") => ({
	ok: false as const,
	error: { code: "unknown" as const, message, status },
})
