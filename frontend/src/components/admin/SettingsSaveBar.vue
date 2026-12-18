<script setup lang="ts">
import { Button } from "frappe-ui"
import type { ApiError } from "@/api/errors"
import { __ } from "@/i18n/translate"

defineProps<{ dirty: boolean; saving: boolean; error: ApiError | null; message?: string }>()
const emit = defineEmits<{ save: []; reset: [] }>()
</script>

<template>
	<div class="sticky bottom-0 flex flex-wrap items-center gap-3 border-t cp-line bg-cp-bg px-6 py-3">
		<Button variant="solid" :loading="saving" :disabled="!dirty || saving" @click="emit('save')">
			{{ __("Save") }}
		</Button>
		<Button variant="subtle" :disabled="!dirty || saving" @click="emit('reset')">
			{{ __("Discard changes") }}
		</Button>
		<p v-if="dirty" class="cp-muted text-sm">{{ __("You have unsaved changes.") }}</p>
		<p v-else-if="message" class="text-sm" role="status">{{ message }}</p>
		<p v-if="error" role="alert" class="text-sm font-semibold">{{ error.message || __("Could not save.") }}</p>
	</div>
</template>
