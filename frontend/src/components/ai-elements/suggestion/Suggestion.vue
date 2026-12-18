<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { Button } from "@/chat/ui/button"
import { cn } from "@/lib/utils"

const props = defineProps<{ suggestion: string; class?: HTMLAttributes["class"] }>()
const emit = defineEmits<{ click: [suggestion: string] }>()
</script>

<template>
	<Button
		type="button"
		variant="outline"
		size="sm"
		:class="cn('h-auto cursor-pointer rounded-full px-4 py-1.5 text-sm', props.class)"
		@click="emit('click', props.suggestion)"
	>
		<slot>{{ props.suggestion }}</slot>
	</Button>
</template>
