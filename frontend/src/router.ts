import { createRouter, createWebHistory, type RouteRecordRaw } from "vue-router"
import type { Component } from "vue"
import { __ } from "@/i18n/translate"
import type { RouteKind } from "@/components/shell/gate"

declare module "vue-router" {
	interface RouteMeta {
		kind: RouteKind
		title: string
	}
}

const page = () => import("./views/PlaceholderView.vue")

// Titles are literal so the extractor finds them. The chat routes are in chat/router.ts (other entry).
const route = (
	path: string,
	name: string,
	kind: RouteKind,
	title: string,
	component: () => Promise<Component> = page,
): RouteRecordRaw => ({
	path,
	name,
	component,
	meta: { kind, title },
})

export const routes: RouteRecordRaw[] = [
	{ path: "/", redirect: "/settings/general" },
	{ path: "/settings", redirect: "/settings/general" },
	route("/settings/general", "settings-general", "settings", __("General"), () => import("./views/settings/GeneralSettings.vue")),
	route("/settings/providers", "settings-providers", "settings", __("Providers"), () => import("./views/settings/ProviderList.vue")),
	route("/settings/providers/:name", "settings-provider", "settings", __("Providers"), () => import("./views/settings/ProviderForm.vue")),
	route("/settings/apps", "settings-apps", "settings", __("Apps and knowledge"), () => import("./views/settings/AppsRag.vue")),
	route("/settings/field-blocks", "settings-field-blocks", "settings", __("Blocked fields"), () => import("./views/settings/FieldBlocks.vue")),
	route("/settings/restrictions", "settings-restrictions", "settings", __("Restrictions"), () => import("./views/settings/Restrictions.vue")),
	route("/settings/summary", "settings-summary", "settings", __("Summaries"), () => import("./views/settings/SummaryDoctypes.vue")),
	route("/settings/tools", "settings-tools", "settings", __("Tools and skills"), () => import("./views/settings/ToolsSkills.vue")),
	route("/settings/ops", "settings-ops", "settings", __("Operations"), () => import("./views/settings/OpsOverview.vue")),
	route("/settings/audit", "settings-audit", "settings", __("Audit log"), () => import("./views/settings/AuditLog.vue")),
	route("/settings/skills", "skills-list", "skills", __("Skills"), () => import("./views/settings/SkillList.vue")),
	route("/settings/skills/:name", "skill", "skills", __("Skills"), () => import("./views/settings/SkillForm.vue")),
	route("/agents", "agents-list", "agents", __("Agents"), () => import("./views/agents/AgentList.vue")),
	route("/agents/:name", "agent", "agents", __("Agents"), () => import("./views/agents/AgentForm.vue")),
	// agents used to live under the settings
	{ path: "/settings/agents", redirect: "/agents" },
	{ path: "/settings/agents/:name", redirect: (to) => `/agents/${encodeURIComponent(String(to.params.name))}` },
	{ path: "/:pathMatch(.*)*", redirect: "/settings/general" },
]

export const router = createRouter({ history: createWebHistory("/compass"), routes })

router.afterEach((to) => {
	document.title = `${to.meta.title} · Compass`
})
