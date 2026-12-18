<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { cn } from "@/lib/utils"

const props = defineProps<{ from: "user" | "assistant"; class?: HTMLAttributes["class"] }>()
</script>

<template>
	<article
		:class="
			cn(
				'group mx-auto flex w-full max-w-3xl gap-3 px-4 py-2',
				props.from === 'user' ? 'is-user justify-end' : 'is-assistant',
				props.class,
			)
		"
	>
		<slot />
	</article>
</template>
