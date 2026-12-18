<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { Collapsible } from "@/chat/ui/collapsible"
import { cn } from "@/lib/utils"

const props = defineProps<{ class?: HTMLAttributes["class"] }>()
</script>

<template>
	<Collapsible :class="cn('group w-full not-prose mb-1 w-full rounded-md border bg-card text-sm', props.class)" data-testid="tool-chip">
		<slot />
	</Collapsible>
</template>
