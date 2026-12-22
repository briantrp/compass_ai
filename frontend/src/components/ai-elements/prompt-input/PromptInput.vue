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
		<InputGroup :class="cn('rounded-xl bg-background p-1 shadow-cp has-[[data-slot=input-group-control]:focus-visible]:border-cp-subtle has-[[data-slot=input-group-control]:focus-visible]:ring-0 has-disabled:bg-background has-disabled:opacity-100 dark:bg-background dark:has-disabled:bg-background', props.disabled && 'opacity-60', props.class)">
			<slot />
		</InputGroup>
	</form>
</template>
