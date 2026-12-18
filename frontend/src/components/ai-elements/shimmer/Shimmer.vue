<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { cn } from "@/lib/utils"

// Changed: plain CSS animation (.cp-shimmer in styles/theme.css) instead of the motion-v library.
const props = withDefaults(defineProps<{ as?: string; class?: HTMLAttributes["class"]; duration?: number }>(), {
	as: "span",
	duration: 2,
})
</script>

<template>
	<component :is="props.as" :class="cn('cp-shimmer', props.class)" :style="{ animationDuration: `${props.duration}s` }">
		<slot />
	</component>
</template>
