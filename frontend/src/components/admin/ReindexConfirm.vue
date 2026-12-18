<script setup lang="ts">
import { Button, Dialog } from "frappe-ui"
import { __ } from "@/i18n/translate"

const props = defineProps<{ signature: string | null; documents: number }>()
const emit = defineEmits<{ confirm: [signature: string]; cancel: [] }>()

function confirm(): void {
	if (props.signature !== null) emit("confirm", props.signature)
}
</script>

<template>
	<Dialog :open="true" :title="__('Rebuild the search index')" @update:open="(v: boolean) => !v && emit('cancel')">
		<template #default>
			<p>{{ __("Rebuilding the search index takes a while. Answers use no app knowledge until it is done.") }}</p>
			<p class="mt-2 cp-muted">{{ __("Documents to index: {0}", [documents]) }}</p>
			<p v-if="signature === null" class="mt-2 font-semibold" data-test="unknown">
				{{ __("The embedding size is not known yet. Test the provider first.") }}
			</p>
			<p v-else class="mt-2 font-mono text-sm" data-test="signature">{{ signature }}</p>
		</template>
		<template #actions>
			<Button variant="solid" :disabled="signature === null" data-test="confirm" @click="confirm">
				{{ __("Rebuild") }}
			</Button>
			<Button variant="subtle" data-test="cancel" @click="emit('cancel')">{{ __("Cancel") }}</Button>
		</template>
	</Dialog>
</template>
