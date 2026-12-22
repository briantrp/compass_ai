<script setup lang="ts">
import { computed, ref } from "vue"
import { RouterView, useRoute } from "vue-router"
import { SidebarInset, SidebarProvider, SidebarTrigger } from "@/chat/ui/sidebar"
import { gateFor } from "@/components/shell/gate"
import { provideBoot, type BootState } from "@/composables/useBoot"
import { SIDEBAR_STORAGE_KEY } from "@/composables/useSidebar"
import { provideUserName } from "@/composables/useUserName"
import { __ } from "@/i18n/translate"
import type { BootResult } from "@/boot"
import ChatGate from "./ChatGate.vue"
import ChatSidebar from "./shell/ChatSidebar.vue"

const props = defineProps<{ boot: BootResult }>()

const state = ref<BootState>(
	props.boot.status === "ready" ? { status: "ready", boot: props.boot.boot } : { status: "failed" },
)
provideBoot(state)
provideUserName(props.boot.transport?.first_name ?? "")

const access = computed(() =>
	state.value.status === "ready" ? state.value.boot.access : { user: false, admin: false, builder: false },
)
const route = useRoute()
const reason = computed(() => {
	const gate = gateFor("chat", state.value)
	// Open proposals stay reachable while AI is off. An unresolved first route shows no gate yet, else it would flash.
	if (gate?.startsWith("off_") && (route.meta.withoutAi || route.matched.length === 0)) return null
	return gate
})

function reload(): void {
	location.reload()
}

function readOpen(): boolean {
	try {
		return localStorage.getItem(SIDEBAR_STORAGE_KEY) !== "1"
	} catch {
		// blocked storage only forgets the choice
		return true
	}
}

function persist(open: boolean): void {
	try {
		localStorage.setItem(SIDEBAR_STORAGE_KEY, open ? "0" : "1")
	} catch {
		// see readOpen
	}
}
</script>

<template>
	<SidebarProvider :default-open="readOpen()" class="h-svh overflow-hidden" @update:open="persist">
		<a
			href="#main"
			class="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-background focus:p-2"
		>
			{{ __("Skip to content") }}
		</a>
		<ChatSidebar :access="access" />
		<SidebarInset id="main" class="h-svh min-h-0 min-w-0 overflow-hidden md:h-[calc(100svh-1rem)]">
			<!-- the bar's own button is gone with the bar: a second one stays in the page -->
			<SidebarTrigger class="absolute left-3 top-3 z-10 group-has-[[data-state=expanded]]/sidebar-wrapper:hidden" />
			<ChatGate v-if="reason" :reason="reason" :is-admin="access.admin" @reload="reload" />
			<Suspense v-else>
				<RouterView />
				<template #fallback><div class="p-8" aria-busy="true"></div></template>
			</Suspense>
		</SidebarInset>
	</SidebarProvider>
</template>
