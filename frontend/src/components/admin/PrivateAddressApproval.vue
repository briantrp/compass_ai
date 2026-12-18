<script setup lang="ts">
import { ref } from "vue"
import { Button, Dialog } from "frappe-ui"
import { approvePrivateAddress } from "@/api/admin"
import type { ApiError } from "@/api/errors"
import { __ } from "@/i18n/translate"

const props = defineProps<{ provider: string; address: string }>()
const emit = defineEmits<{ approved: []; cancel: [] }>()

const open = ref(true)
const busy = ref(false)
const error = ref<ApiError | null>(null)

/** Approval is its own click, never preselected (API-11). */
async function approve(): Promise<void> {
	busy.value = true
	error.value = null
	const result = await approvePrivateAddress(props.provider, props.address)
	busy.value = false
	if (result.ok) emit("approved")
	else error.value = result.error
}

function cancel(): void {
	open.value = false
	emit("cancel")
}
</script>

<template>
	<Dialog :open="open" :title="__('Approve private address')" @update:open="(v: boolean) => !v && cancel()">
		<template #default>
			<p class="font-mono" data-test="address">{{ address }}</p>
			<p class="mt-2">{{ __("This address is on a private network. Approve it only if you trust it.") }}</p>
			<p v-if="error" role="alert" class="mt-2 font-semibold">{{ error.message || __("Could not approve.") }}</p>
		</template>
		<template #actions>
			<Button variant="solid" :loading="busy" data-test="approve" @click="approve">{{ __("Approve") }}</Button>
			<Button variant="subtle" data-test="cancel" @click="cancel">{{ __("Cancel") }}</Button>
		</template>
	</Dialog>
</template>
