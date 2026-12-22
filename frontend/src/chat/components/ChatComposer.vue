<script setup lang="ts">
import { computed, nextTick, ref } from "vue"
import PromptInput from "@/components/ai-elements/prompt-input/PromptInput.vue"
import PromptInputSubmit from "@/components/ai-elements/prompt-input/PromptInputSubmit.vue"
import PromptInputTextarea from "@/components/ai-elements/prompt-input/PromptInputTextarea.vue"
import { InputGroupAddon } from "@/chat/ui/input-group"
import { __ } from "@/i18n/translate"
import type { BootData } from "@/types/boot"
import ProviderPicker from "./ProviderPicker.vue"

const COUNTER_FROM = 0.8

const props = defineProps<{
	disabled: boolean
	disabledReason: string | null
	streaming: boolean
	maxChars: number
	stopping?: boolean
	providers?: BootData["chat_providers"]
}>()
const provider = defineModel<string | null>("provider", { default: null })
const emit = defineEmits<{ send: [text: string]; stop: [] }>()

const text = ref("")
const box = ref<InstanceType<typeof PromptInputTextarea> | null>(null)
const trimmed = computed(() => text.value.trim())
const showCounter = computed(() => text.value.length >= props.maxChars * COUNTER_FROM)
const tooLong = computed(() => text.value.length > props.maxChars)
const cannotSend = computed(() => props.disabled || !trimmed.value || tooLong.value)

function submit(): void {
	// while Kai answers the text goes to the queue, the parent decides
	if (!trimmed.value || props.disabled || tooLong.value) return
	// the text stays until the parent confirms the send with clear()
	emit("send", trimmed.value)
}

function onEscape(): void {
	// Escape belongs to an open dialog unless an answer runs
	if (props.streaming) emit("stop")
}

function clear(): void {
	text.value = ""
	void nextTick(() => {
		box.value?.fit()
		box.value?.focus()
	})
}

function focus(): void {
	box.value?.focus()
}

defineExpose({ clear, focus })
</script>

<template>
	<div class="w-full">
		<p v-if="disabledReason" class="px-2 pb-1.5 text-sm text-muted-foreground">{{ disabledReason }}</p>
		<PromptInput :disabled="disabled" @submit="submit">
			<PromptInputTextarea
				ref="box"
				v-model="text"
				:disabled="disabled"
				:placeholder="__('Ask Kai')"
				:label="__('Ask Kai')"
				@submit="submit"
				@escape="onEscape"
			/>
			<!-- footer of the prompt block: provider on the left, send on the right, both under the text line -->
			<InputGroupAddon align="block-end" class="items-center justify-between px-1.5 pb-1">
				<ProviderPicker v-if="providers?.length" v-model="provider" :providers="providers" />
				<span v-else></span>
				<PromptInputSubmit
					:streaming="streaming"
					:disabled="cannotSend && !streaming"
					:send-label="__('Send message')"
					:stop-label="stopping ? __('Stopping') : __('Stop')"
					@stop="emit('stop')"
				/>
			</InputGroupAddon>
		</PromptInput>
		<p v-if="!trimmed && !disabled && !streaming" class="sr-only">{{ __("Message is empty.") }}</p>
		<p v-if="showCounter" class="pt-1 text-right text-xs text-muted-foreground" :class="{ 'font-semibold': tooLong }">
			{{ text.length }} / {{ maxChars }}
		</p>
	</div>
</template>
