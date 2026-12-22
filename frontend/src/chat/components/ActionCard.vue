<script setup lang="ts">
import { CheckIcon, ClockIcon, LoaderCircleIcon, TriangleAlertIcon, XIcon } from "lucide-vue-next"
import { computed, inject, ref, shallowRef, useId } from "vue"
import { approveAction, getAction, rejectAction } from "@/api/actions"
import type { ApiResult } from "@/api/client"
import { apiErrorText, type ApiError } from "@/api/errors"
import { transportLang } from "@/api/transport"
import { Button } from "@/chat/ui/button"
import { Textarea } from "@/chat/ui/textarea"
import {
	Confirmation,
	ConfirmationAction,
	ConfirmationActions,
	ConfirmationTitle,
} from "@/components/ai-elements/confirmation"
import type { ToolState } from "@/components/ai-elements/types"
import { BOOT_KEY } from "@/composables/useBoot"
import { __ } from "@/i18n/translate"
import type { ActionItem, ActionStatus } from "@/types/actions"
import { draftOf, editedPayload, type ActionDraft } from "@/utils/actionValue"
import { docUrl } from "@/utils/links"
import ActionChanges from "./ActionChanges.vue"
import ActionField from "./ActionField.vue"
import ActionRows from "./ActionRows.vue"
import { FIX_KEY, fixRequest } from "./fixAction"

// A proposed change. The card shows all of it; only the buttons here write anything, and the server
// checks every right again when the user approves.
// role="group" below: the Alert underneath would otherwise announce the whole card as an alert.
const props = defineProps<{ action: ActionItem }>()
const emit = defineEmits<{ updated: [action: ActionItem] }>()

const boot = inject(BOOT_KEY, null)
const askKai = inject(FIX_KEY, null)
// Why approving is impossible right now; rejecting stays possible. A missing provider is no reason:
// writing needs no model.
const approvalOff = computed(() => {
	if (boot?.value.status !== "ready") return ""
	if (boot.value.boot.ai_state === "off_disabled") return __("Compass is switched off on this site.")
	return boot.value.boot.writes_enabled ? "" : __("Write actions are switched off on this site.")
})

const id = useId()
const busy = ref(false)
const draft = ref<ActionDraft | null>(null)
const failure = ref<string | null>(null)
const form = ref<HTMLFormElement | null>(null)
// the answer of the server wins until the parent hands in a newer copy
const answer = shallowRef<{ base: ActionItem; next: ActionItem } | null>(null)
const current = computed(() => (answer.value?.base === props.action ? answer.value.next : props.action))

const pending = computed(() => current.value.status === "pending")
// nothing to read means nothing to approve (for example a field the user may no longer see)
const hasContent = computed(() => current.value.changes.length > 0 || current.value.text !== "")

const title = computed(() => {
	switch (current.value.tool) {
		case "add_comment":
			return __("Add a comment")
		case "update_document":
			return __("Change a document")
		case "create_draft":
			return __("Create a draft")
		default:
			return current.value.tool
	}
})

const STATUS_ICONS = {
	pending: ClockIcon,
	approved: LoaderCircleIcon,
	rejected: XIcon,
	executed: CheckIcon,
	failed: TriangleAlertIcon,
	expired: ClockIcon,
} as const
const statusText = computed(() => {
	const texts: Record<ActionStatus, string> = {
		pending: __("Waiting for your approval"),
		approved: __("Approved, being written"),
		rejected: __("Rejected. Nothing was changed."),
		executed: __("Done. The change was written."),
		failed: __("Failed. Nothing was changed."),
		expired: __("Expired. Nothing was changed."),
	}
	return texts[current.value.status]
})

const state = computed<ToolState>(() => {
	switch (current.value.status) {
		case "pending":
			return "approval-requested"
		case "approved":
			return "approval-responded"
		case "executed":
			return "output-available"
		case "rejected":
			return "output-denied"
		default:
			return "output-error"
	}
})
const approval = computed(() =>
	pending.value
		? { id: current.value.name }
		: { id: current.value.name, approved: current.value.status !== "rejected" },
)

const expires = computed(() => {
	const at = new Date(current.value.expires_on.replace(" ", "T"))
	return Number.isNaN(at.getTime()) ? "" : at.toLocaleString(transportLang())
})

// the server's own sentence says why (changed document, switched off); it is translated there
function errorText(error: ApiError): string {
	return error.code === "unknown" && error.message ? error.message : apiErrorText(error)
}

async function decide(call: () => Promise<ApiResult<ActionItem>>): Promise<void> {
	busy.value = true
	failure.value = null
	const base = props.action
	let result = await call()
	if (result.ok) draft.value = null
	else {
		failure.value = errorText(result.error)
		// it may have been decided elsewhere (second tab): show what is stored
		result = await getAction(base.name)
	}
	if (result.ok) {
		answer.value = { base, next: result.data }
		emit("updated", result.data)
	}
	busy.value = false
}

function approve(): void {
	// a half-typed number or date reads as empty: sending it would clear the field
	if (form.value && !form.value.reportValidity()) return
	const action = current.value
	const payload = draft.value ? editedPayload(action, draft.value) : undefined
	void decide(() => approveAction(action.name, payload))
}

function reject(): void {
	const name = current.value.name
	void decide(() => rejectAction(name))
}
</script>

<template>
	<Confirmation
		:state="state"
		:approval="approval"
		role="group"
		:aria-labelledby="`${id}-title`"
		class="my-2 gap-3 p-3"
		data-testid="action-card"
	>
		<div class="flex flex-col gap-1">
			<p :id="`${id}-title`" class="text-sm font-semibold text-foreground">{{ title }}</p>
			<p class="break-words text-sm">
				{{ current.reference_doctype }}
				<a
					v-if="current.reference_name"
					:href="docUrl(current.reference_doctype, current.reference_name)"
					class="font-medium underline underline-offset-4"
					>{{ current.reference_name }}</a
				>
				<span v-else class="text-muted-foreground">{{ __("(new)") }}</span>
			</p>
			<p v-if="current.agent_run" class="text-xs text-muted-foreground">{{ __("Proposed by an agent") }}</p>
		</div>

		<!-- Enter in a field must not write anything: only the button approves -->
		<form v-if="draft && pending" ref="form" class="flex flex-col gap-2" @submit.prevent>
			<!-- the label wraps its field; Textarea renders a real <textarea> the lint rule cannot see -->
			<!-- eslint-disable vuejs-accessibility/label-has-for -->
			<label v-if="current.tool === 'add_comment'" :for="`${id}-text`" class="flex flex-col gap-1 text-xs font-semibold">
				{{ __("Text") }}
				<Textarea :id="`${id}-text`" v-model="draft.text" />
			</label>
			<template v-else>
				<label
					v-for="change in current.changes.filter((c) => c.fieldtype !== 'Table')"
					:key="change.fieldname"
					:for="`${id}-${change.fieldname}`"
					class="flex flex-col gap-1 text-xs font-semibold"
				>
					{{ change.label || change.fieldname }}
					<ActionField :id="`${id}-${change.fieldname}`" v-model="draft.values[change.fieldname]!" :change="change" />
				</label>
				<!-- rows are shown, not edited: to change them, reject and ask again -->
				<ActionRows v-for="change in current.changes.filter((c) => c.fieldtype === 'Table')" :key="change.fieldname" :change="change" />
			</template>
			<!-- eslint-enable vuejs-accessibility/label-has-for -->
		</form>
		<template v-else>
			<ActionChanges v-if="current.changes.length" :changes="current.changes" />
			<div v-if="current.text" class="flex flex-col gap-1">
				<span class="text-xs font-semibold">{{ __("Text") }}</span>
				<p class="max-h-64 overflow-y-auto whitespace-pre-wrap break-words rounded-md border bg-background p-2" data-testid="text">{{ current.text }}</p>
			</div>
			<p v-if="!hasContent" class="text-sm text-muted-foreground">
				{{ __("The content of this proposal cannot be shown to you.") }}
			</p>
		</template>

		<ConfirmationTitle class="flex items-center gap-2" :class="{ 'text-destructive': current.status === 'failed' }">
			<component :is="STATUS_ICONS[current.status]" class="size-4 shrink-0" aria-hidden="true" />
			<span role="status">{{ statusText }}</span>
		</ConfirmationTitle>
		<p v-if="current.error" class="break-words text-sm text-destructive">{{ current.error }}</p>
		<p v-if="pending && expires" class="text-xs text-muted-foreground">{{ __("Expires on {0}", [expires]) }}</p>
		<p v-if="pending && approvalOff" :id="`${id}-off`" class="text-sm text-muted-foreground">{{ approvalOff }}</p>
		<p v-if="failure" role="alert" class="text-sm text-destructive">{{ failure }}</p>

		<div v-if="current.status === 'failed' && askKai" class="flex justify-end">
			<Button variant="outline" size="sm" type="button" @click="askKai(fixRequest(current))">{{ __("Fix with Kai") }}</Button>
		</div>

		<ConfirmationActions class="flex-wrap">
			<ConfirmationAction variant="outline" :disabled="busy" @click="reject">{{ __("Reject") }}</ConfirmationAction>
			<ConfirmationAction v-if="draft" variant="outline" :disabled="busy" @click="draft = null">{{
				__("Cancel editing")
			}}</ConfirmationAction>
			<ConfirmationAction v-else-if="hasContent && !approvalOff" variant="outline" :disabled="busy" @click="draft = draftOf(current)">{{
				__("Edit")
			}}</ConfirmationAction>
			<ConfirmationAction
				:disabled="busy || !hasContent || !!approvalOff"
				:aria-describedby="approvalOff ? `${id}-off` : undefined"
				@click="approve"
				>{{
				draft ? __("Approve edited") : __("Approve")
			}}</ConfirmationAction>
		</ConfirmationActions>
	</Confirmation>
</template>
