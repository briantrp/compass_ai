<script setup lang="ts">
import { PanelLeftOpen } from "lucide-vue-next"
import { onBeforeUnmount, onMounted, watch } from "vue"
import { useRoute } from "vue-router"
import { useSidebar } from "@/composables/useSidebar"
import { __ } from "@/i18n/translate"
import type { BootData } from "@/types/boot"
import AppSidebar from "./AppSidebar.vue"

defineProps<{ access: BootData["access"] }>()

const route = useRoute()
const { open, isMobile, toggle, closeOverlay } = useSidebar()

// a phone shows the bar as an overlay: choosing a page puts it away
watch(() => route.fullPath, closeOverlay)

function onKeydown(event: KeyboardEvent): void {
	if (event.key === "Escape" && isMobile.value) closeOverlay()
}
onMounted(() => document.addEventListener("keydown", onKeydown))
onBeforeUnmount(() => document.removeEventListener("keydown", onKeydown))
</script>

<template>
	<div class="flex h-full bg-cp-canvas text-cp-text">
		<a
			href="#main"
			class="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-cp-bg focus:p-2"
		>
			{{ __("Skip to content") }}
		</a>
		<div v-if="isMobile && open" class="fixed inset-0 z-30 bg-cp-text-strong/40" aria-hidden="true" @click="closeOverlay"></div>
		<div
			id="app-sidebar"
			class="shrink-0 overflow-hidden bg-cp-canvas transition-[width,transform] duration-200"
			:class="[
				isMobile ? 'fixed inset-y-0 left-0 z-40 w-64 border-r cp-line' : open ? 'w-64' : 'w-0',
				isMobile && !open ? '-translate-x-full' : '',
			]"
			:inert="!open"
		>
			<AppSidebar :access="access" />
		</div>
		<main
			id="main"
			class="relative my-2 mr-2 flex min-w-0 flex-1 flex-col overflow-hidden rounded-2xl border cp-line bg-cp-bg shadow-cp"
			:class="open && !isMobile ? '' : 'ml-2'"
		>
			<button
				v-if="!open"
				type="button"
				class="absolute left-3 top-3 z-10 rounded-lg p-1.5 text-cp-subtle hover:bg-cp-hover"
				:aria-label="__('Open sidebar')"
				aria-expanded="false"
				aria-controls="app-sidebar"
				@click="toggle"
			>
				<PanelLeftOpen class="h-4 w-4" aria-hidden="true" />
			</button>
			<div class="cp-page min-h-0 flex-1 overflow-auto" :class="!open ? 'pt-11' : ''">
				<slot />
			</div>
		</main>
	</div>
</template>
