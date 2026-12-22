<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { ArrowUpIcon, SquareIcon } from "lucide-vue-next"
import { InputGroupButton } from "@/chat/ui/input-group"

// Changed: two states only, send and stop (the stop button is a click, not a submit).
defineProps<{ streaming: boolean; disabled: boolean; sendLabel: string; stopLabel: string }>()
const emit = defineEmits<{ stop: [] }>()
</script>

<template>
	<InputGroupButton
		v-if="streaming"
		type="button"
		variant="outline"
		size="icon-sm"
		class="size-7 rounded-md"
		:aria-label="stopLabel"
		@click="emit('stop')"
	>
		<SquareIcon class="size-3.5 fill-current" aria-hidden="true" />
	</InputGroupButton>
	<InputGroupButton v-else type="submit" variant="default" size="icon-sm" class="size-7 rounded-md" :disabled="disabled" :aria-label="sendLabel">
		<ArrowUpIcon class="size-4" aria-hidden="true" />
	</InputGroupButton>
</template>
