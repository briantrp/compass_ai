<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { cn } from "@/lib/utils"

// Changed: wraps instead of scrolling sideways, so no scroll area is needed.
const props = defineProps<{ class?: HTMLAttributes["class"] }>()
</script>

<template>
	<ul :class="cn('flex flex-wrap items-center justify-center gap-2', props.class)">
		<slot />
	</ul>
</template>
