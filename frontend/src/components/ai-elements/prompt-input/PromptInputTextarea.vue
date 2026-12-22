<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { InputGroupTextarea } from "@/chat/ui/input-group"
import { ref } from "vue"

const MAX_HEIGHT_PX = 192

// Changed: v-model, autosize in script (field-sizing is not in every browser), Escape event for stop.
const text = defineModel<string>({ required: true })
defineProps<{ placeholder: string; label: string; disabled?: boolean }>()
const emit = defineEmits<{ submit: []; escape: [] }>()

const box = ref<{ $el: HTMLTextAreaElement } | null>(null)

function fit(): void {
	const el = box.value?.$el
	if (!el) return
	el.style.height = "auto"
	el.style.height = `${Math.min(el.scrollHeight, MAX_HEIGHT_PX)}px`
}

function onKeydown(event: KeyboardEvent): void {
	if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
		event.preventDefault()
		emit("submit")
	} else if (event.key === "Escape") {
		emit("escape")
	}
}

defineExpose({ fit, focus: () => box.value?.$el.focus() })
</script>

<template>
	<InputGroupTextarea
		ref="box"
		v-model="text"
		rows="1"
		name="message"
		:disabled="disabled"
		:placeholder="placeholder"
		:aria-label="label"
		class="max-h-48 min-h-9 px-2.5 text-sm"
		@input="fit"
		@keydown="onKeydown"
	/>
</template>
