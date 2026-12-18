<script setup lang="ts">
import { computed, ref } from "vue"
import { apiErrorText } from "@/api/errors"
import { confirmTool } from "@/api/chat"
import {
	Confirmation,
	ConfirmationAccepted,
	ConfirmationAction,
	ConfirmationActions,
	ConfirmationRejected,
	ConfirmationRequest,
	ConfirmationTitle,
} from "@/components/ai-elements/confirmation"
import type { ToolState } from "@/components/ai-elements/types"
import { __ } from "@/i18n/translate"

// A tool asks before it changes data. Allow and Deny go to the server, which checks the permission again.
// The state follows the stream (approval of the step); the answer of the user is shown at once.
const props = defineProps<{
	message: string
	callId: string
	name: string
	summary: string
	approval: "requested" | "accepted" | "rejected"
}>()

const answered = ref<boolean | null>(null)
const failure = ref<string | null>(null)
const busy = ref(false)

const approved = computed(() => (props.approval === "requested" ? answered.value : props.approval === "accepted"))
const state = computed<ToolState>(() => (approved.value === null ? "approval-requested" : "approval-responded"))

const approvalPart = computed(() => (approved.value === null ? { id: props.callId } : { id: props.callId, approved: approved.value }))

async function answer(approve: boolean): Promise<void> {
	busy.value = true
	failure.value = null
	const result = await confirmTool(props.message, props.callId, approve)
	busy.value = false
	if (result.ok) answered.value = approve
	else failure.value = apiErrorText(result.error)
}
</script>

<template>
	<Confirmation :state="state" :approval="approvalPart" class="mt-1" data-testid="tool-approval">
		<ConfirmationTitle>
			<ConfirmationRequest>{{ __("Kai wants to run {0}: {1}", [name, summary]) }}</ConfirmationRequest>
			<ConfirmationAccepted>{{ __("You allowed {0}.", [name]) }}</ConfirmationAccepted>
			<ConfirmationRejected>{{ __("You denied {0}.", [name]) }}</ConfirmationRejected>
		</ConfirmationTitle>
		<ConfirmationActions>
			<ConfirmationAction variant="outline" :disabled="busy" @click="answer(false)">{{ __("Deny") }}</ConfirmationAction>
			<ConfirmationAction :disabled="busy" @click="answer(true)">{{ __("Allow") }}</ConfirmationAction>
		</ConfirmationActions>
		<p v-if="failure" role="alert" class="text-xs text-destructive">{{ failure }}</p>
	</Confirmation>
</template>
