<script setup lang="ts">
import { computed, onMounted, ref } from "vue"
import { RouterLink } from "vue-router"
import { FormControl, Skeleton } from "frappe-ui"
import { listDocs } from "@/api/settings"
import type { ApiError } from "@/api/errors"
import SettingsSaveBar from "@/components/admin/SettingsSaveBar.vue"
import { useSettingsDoc } from "@/composables/useSettingsDoc"
import { __ } from "@/i18n/translate"
import { isObj, parseDoc, type SettingsDoc } from "@/types/admin"

const { doc, state, dirty, conflict, save, reset, reload } = useSettingsDoc<SettingsDoc>(
	"Compass Settings",
	"Compass Settings",
	parseDoc<SettingsDoc>("Compass Settings"),
)
const saving = ref(false)
const error = ref<ApiError | null>(null)
const message = ref("")
const providers = ref<{ name: string; kind: string }[]>([])

onMounted(async () => {
	const result = await listDocs(
		"Compass Provider",
		{ fields: ["name", "kind"], start: 0, pageLength: 100 },
		(r) => (isObj(r) && typeof r.name === "string" ? { name: r.name, kind: String(r.kind) } : null),
	)
	if (result.ok) providers.value = result.data.items
})

const options = (kind: string) => [
	{ label: "", value: "" },
	...providers.value.filter((p) => p.kind === kind).map((p) => ({ label: p.name, value: p.name })),
]

const daysError = (v: number | undefined): string =>
	Number.isInteger(v) && (v as number) >= 1 ? "" : __("Enter a whole number of 1 or more.")
const retentionError = computed(() => daysError(doc.value?.retention_days))
const auditError = computed(() => daysError(doc.value?.audit_retention_days))
// 0 means unlimited (DECISIONS 3)
const limitError = computed(() => {
	const v = doc.value?.daily_token_limit
	return Number.isInteger(v) && (v as number) >= 0 ? "" : __("Enter a whole number of 0 or more. 0 means no limit.")
})
const invalid = computed(() => [retentionError, auditError, limitError].some((e) => e.value !== ""))

type NumberKey = "retention_days" | "audit_retention_days" | "daily_token_limit"
function setNumber(key: NumberKey, value: unknown): void {
	if (doc.value) doc.value[key] = value === "" || value === null ? NaN : Number(value)
}

async function onSave(): Promise<void> {
	if (invalid.value) return
	saving.value = true
	error.value = null
	message.value = ""
	const result = await save()
	saving.value = false
	if (result.ok) message.value = __("Saved.")
	else error.value = result.error
}
</script>

<template>
	<section class="flex min-h-full flex-col">
		<div class="flex-1 p-8">
			<h1 class="mb-6 text-2xl font-semibold">{{ __("General") }}</h1>
			<div v-if="state.status === 'loading' || state.status === 'idle'" class="space-y-3" aria-busy="true">
				<Skeleton class="h-8 w-64" />
				<Skeleton class="h-8 w-64" />
			</div>
			<div v-else-if="state.status === 'error'" role="alert">
				<p>{{ __("Could not load the settings.") }}</p>
				<button type="button" class="underline" @click="reload">{{ __("Reload") }}</button>
			</div>
			<form v-else-if="doc" class="flex max-w-xl flex-col gap-5" @submit.prevent="onSave">
				<FormControl
					type="checkbox"
					:label="__('Compass is switched on')"
					:model-value="!!doc.enabled"
					@update:model-value="(v: boolean) => (doc!.enabled = v ? 1 : 0)"
				/>
				<FormControl
					type="number"
					:label="__('Keep conversations for (days)')"
					:model-value="doc.retention_days"
					:error="retentionError"
					@update:model-value="(v: unknown) => setNumber('retention_days', v)"
				/>
				<FormControl
					type="number"
					:label="__('Daily token limit')"
					:description="__('Per user. 0 means no limit.')"
					:model-value="doc.daily_token_limit"
					:error="limitError"
					@update:model-value="(v: unknown) => setNumber('daily_token_limit', v)"
				/>
				<FormControl
					type="number"
					:label="__('Keep the audit log for (days)')"
					:model-value="doc.audit_retention_days"
					:error="auditError"
					@update:model-value="(v: unknown) => setNumber('audit_retention_days', v)"
				/>
				<FormControl
					type="checkbox"
					:label="__('Redact payment card numbers')"
					:model-value="doc.redact_payment_cards !== 0"
					@update:model-value="(v: boolean) => (doc!.redact_payment_cards = v ? 1 : 0)"
				/>
				<FormControl
					type="checkbox"
					:label="__('Redact IBANs')"
					:model-value="doc.redact_ibans !== 0"
					@update:model-value="(v: boolean) => (doc!.redact_ibans = v ? 1 : 0)"
				/>
				<FormControl
					type="select"
					:label="__('Chat provider')"
					:options="options('chat')"
					:model-value="doc.chat_provider ?? ''"
					@update:model-value="(v: string) => (doc!.chat_provider = v || null)"
				/>
				<FormControl
					type="select"
					:label="__('Embedding provider')"
					:options="options('embedding')"
					:model-value="doc.embedding_provider ?? ''"
					@update:model-value="(v: string) => (doc!.embedding_provider = v || null)"
				/>
				<!-- a missing value counts as off: only an explicit 1 lets Kai propose changes -->
				<FormControl
					type="checkbox"
					data-test="write-actions"
					:label="__('Allow write actions')"
					:description="
						__(
							'Warning: Kai and agents can then propose comments, field changes and new drafts. Nothing is written until the user approves the proposal. An approved change is saved with the rights of that user and can trigger notifications or other automations of your site.',
						)
					"
					:model-value="doc.write_actions_enabled === 1"
					@update:model-value="(v: boolean) => (doc!.write_actions_enabled = v ? 1 : 0)"
				/>
				<RouterLink to="/settings/providers" class="w-fit underline">{{ __("Manage providers") }}</RouterLink>
				<p v-if="conflict" role="alert" class="font-semibold">
					{{ __("Someone else changed this. Reload to see the latest version.") }}
					<button type="button" class="underline" @click="reload">{{ __("Reload") }}</button>
				</p>
			</form>
		</div>
		<SettingsSaveBar
			v-if="doc"
			:dirty="dirty && !invalid"
			:saving="saving"
			:error="error"
			:message="message"
			@save="onSave"
			@reset="reset"
		/>
	</section>
</template>
