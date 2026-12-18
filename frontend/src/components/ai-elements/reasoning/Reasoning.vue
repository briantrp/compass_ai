<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { computed, provide, ref, watch } from "vue"
import { Collapsible } from "@/chat/ui/collapsible"
import { cn } from "@/lib/utils"
import { ReasoningKey } from "./context"

// Changed: opens while the model thinks and closes at once when the answer starts (no timer, no duration text).
const props = defineProps<{ isStreaming: boolean; class?: HTMLAttributes["class"] }>()

const open = ref(props.isStreaming)
watch(
	() => props.isStreaming,
	(streaming) => {
		open.value = streaming
	},
)

provide(ReasoningKey, { isStreaming: computed(() => props.isStreaming), isOpen: open })
</script>

<template>
	<Collapsible v-model:open="open" :class="cn('mb-2', props.class)">
		<slot />
	</Collapsible>
</template>
