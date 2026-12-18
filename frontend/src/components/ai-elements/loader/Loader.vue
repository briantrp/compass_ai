<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { cn } from "@/lib/utils"

// Changed: decorative only (aria-hidden), the caller names the state in text.
const props = withDefaults(defineProps<{ size?: number; class?: HTMLAttributes["class"] }>(), { size: 16 })
</script>

<template>
	<span :class="cn('inline-flex animate-spin items-center justify-center', props.class)" aria-hidden="true">
		<svg :height="size" :width="size" viewBox="0 0 16 16" stroke-linejoin="round" style="color: currentcolor">
			<path d="M8 0V4" stroke="currentColor" stroke-width="1.5" />
			<path d="M8 16V12" opacity="0.5" stroke="currentColor" stroke-width="1.5" />
			<path d="M3.29773 1.52783L5.64887 4.7639" opacity="0.9" stroke="currentColor" stroke-width="1.5" />
			<path d="M12.7023 1.52783L10.3511 4.7639" opacity="0.1" stroke="currentColor" stroke-width="1.5" />
			<path d="M12.7023 14.472L10.3511 11.236" opacity="0.4" stroke="currentColor" stroke-width="1.5" />
			<path d="M3.29773 14.472L5.64887 11.236" opacity="0.6" stroke="currentColor" stroke-width="1.5" />
			<path d="M15.6085 5.52783L11.8043 6.7639" opacity="0.2" stroke="currentColor" stroke-width="1.5" />
			<path d="M0.391602 10.472L4.19583 9.23598" opacity="0.7" stroke="currentColor" stroke-width="1.5" />
			<path d="M15.6085 10.4722L11.8043 9.2361" opacity="0.3" stroke="currentColor" stroke-width="1.5" />
			<path d="M0.391602 5.52783L4.19583 6.7639" opacity="0.8" stroke="currentColor" stroke-width="1.5" />
		</svg>
	</span>
</template>
