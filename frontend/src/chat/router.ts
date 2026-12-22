import { createRouter, createWebHistory, type RouteRecordRaw } from "vue-router"
import { __ } from "@/i18n/translate"

// The settings routes live in the other entry (src/router.ts) and open as normal page loads.
export const routes: RouteRecordRaw[] = [
	{ path: "/", redirect: "/chat" },
	{ path: "/chat", name: "chat", component: () => import("./views/ChatPage.vue"), meta: { kind: "chat", title: __("Chat") } },
	{ path: "/chat/:conversation", name: "chat-conversation", component: () => import("./views/ChatPage.vue"), meta: { kind: "chat", title: __("Chat") } },
	{ path: "/approvals", name: "approvals", component: () => import("./views/ApprovalsPage.vue"), meta: { kind: "chat", withoutAi: true, title: __("Pending approvals") } },
	{ path: "/:pathMatch(.*)*", redirect: "/chat" },
]

export const router = createRouter({ history: createWebHistory("/compass"), routes })

router.afterEach((to) => {
	document.title = `${String(to.meta.title)} · Compass`
})
