<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { nextTick, provide, ref, watch } from "vue"
import { __ } from "@/i18n/translate"
import { cn } from "@/lib/utils"
import { ConversationKey } from "./context"

const NEAR_BOTTOM_PX = 80

// Changed: own stick-to-bottom logic (no vue-stick-to-bottom, no markdown provider). `signal` changes when
// the content grows; the view follows only while the reader is near the bottom.
const props = defineProps<{ signal: unknown; class?: HTMLAttributes["class"] }>()

const scroller = ref<HTMLElement | null>(null)
const isAtBottom = ref(true)

function onScroll(): void {
	const el = scroller.value
	if (el) isAtBottom.value = el.scrollHeight - el.scrollTop - el.clientHeight <= NEAR_BOTTOM_PX
}

function scrollToBottom(): void {
	const el = scroller.value
	if (el) el.scrollTop = el.scrollHeight
	isAtBottom.value = true
}

watch(
	() => props.signal,
	async () => {
		if (!isAtBottom.value) return
		await nextTick()
		scrollToBottom()
	},
)

provide(ConversationKey, { isAtBottom, scrollToBottom })
</script>

<template>
	<div class="relative min-h-0 flex-1">
		<!-- the log is not a live region: a separate status line announces start and end (NFR-02) -->
		<!-- eslint-disable-next-line vuejs-accessibility/no-static-element-interactions -->
		<div
			ref="scroller"
			:class="cn('h-full overflow-y-auto py-2', props.class)"
			tabindex="0"
			:aria-label="__('Conversation')"
			@scroll="onScroll"
		>
			<slot />
		</div>
		<slot name="overlay" />
	</div>
</template>
