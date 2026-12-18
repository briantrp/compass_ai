<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { InputGroup } from "@/chat/ui/input-group"
import { cn } from "@/lib/utils"

// Changed: no attachments, no provider context. The parent owns the text; this is the form and the frame.
const props = defineProps<{ disabled?: boolean; class?: HTMLAttributes["class"] }>()
const emit = defineEmits<{ submit: [] }>()
</script>

<template>
	<form class="w-full" @submit.prevent="emit('submit')">
		<InputGroup :class="cn('rounded-3xl bg-background shadow-sm', props.disabled && 'opacity-60', props.class)">
			<slot />
		</InputGroup>
	</form>
</template>
