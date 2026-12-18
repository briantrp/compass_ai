<script setup lang="ts">
import { BookmarkIcon } from "lucide-vue-next"
import { Checkpoint, CheckpointIcon } from "@/components/ai-elements/checkpoint"

// A mark in the history, no action: the chat cannot restore an earlier state.
defineProps<{ label: string }>()
</script>

<template>
	<Checkpoint class="mx-auto w-full max-w-3xl px-4 py-2 text-xs" role="separator" :aria-label="label">
		<CheckpointIcon><BookmarkIcon class="size-3.5" aria-hidden="true" /></CheckpointIcon>
		<span class="px-1">{{ label }}</span>
	</Checkpoint>
</template>
