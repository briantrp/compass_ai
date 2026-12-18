<script setup lang="ts">
import { computed, inject, ref } from "vue"
import { useRoute, useRouter } from "vue-router"
import { Button, FormControl, Skeleton } from "frappe-ui"
import { testProvider } from "@/api/admin"
import type { ApiError } from "@/api/errors"
import { insertDoc } from "@/api/settings"
import PrivateAddressApproval from "@/components/admin/PrivateAddressApproval.vue"
import SettingsSaveBar from "@/components/admin/SettingsSaveBar.vue"
import { BOOT_KEY } from "@/composables/useBoot"
import { useSettingsDoc } from "@/composables/useSettingsDoc"
import { __ } from "@/i18n/translate"
import { parseDoc, type ProviderDoc, type TestResult } from "@/types/admin"
import { normalizeAddress } from "@/utils/address"

const PLACEHOLDER = "*****"
const route = useRoute()
const router = useRouter()
const boot = inject(BOOT_KEY, null)

const routeName = String(route.params.name ?? "new")
const isNew = routeName === "new"
const parse = parseDoc<ProviderDoc>("Compass Provider")
const blank: ProviderDoc = {
	doctype: "Compass Provider",
	name: "",
	modified: "",
	provider_name: "",
	kind: "chat",
	base_url: "https://",
	model: "",
	price_in_per_1m: 0,
	price_out_per_1m: 0,
	allow_private_address: 0,
	approved_address: "",
	last_test_ok: 0,
	last_test_at: null,
	last_test_error_kind: "",
	embedding_dimension: 0,
}
const { doc, state, dirty, conflict, save, reset, reload } = useSettingsDoc<ProviderDoc>(
	"Compass Provider",
	routeName,
	parse,
	isNew ? blank : undefined,
)

// The typed key lives only here until saving. The loaded document never holds it.
const newKey = ref("")
const saving = ref(false)
const error = ref<ApiError | null>(null)
const message = ref("")
const testing = ref(false)
const result = ref<TestResult | null>(null)
const askApproval = ref(false)

const anyChange = computed(() => dirty.value || newKey.value !== "")
const address = computed(() => (doc.value ? normalizeAddress(doc.value.base_url) : null))
const kindOptions = [
	{ label: __("Chat"), value: "chat" },
	{ label: __("Embedding"), value: "embedding" },
]

const dataKinds = computed(() => {
	if (doc.value?.kind === "embedding") return __("texts of the apps switched on for knowledge")
	const kinds = boot?.value.status === "ready" ? boot.value.boot.data_kinds : []
	return kinds.length ? kinds.join(", ") : __("your chat messages")
})

const ERRORS: Record<string, () => string> = {
	address_not_allowed: () => __("The address is not allowed."),
	dns: () => __("The host name could not be resolved."),
	timeout: () => __("The provider did not answer in time."),
	auth: () => __("The provider rejected the key."),
	bad_response: () => __("The answer was not in the expected format."),
	too_large: () => __("The answer was larger than allowed."),
}

const errorText = computed(() => {
	const kind = result.value?.error_kind
	if (!kind) return ""
	const fn = ERRORS[kind]
	if (fn) return fn()
	if (kind === "http_4xx") return __("The provider refused the request ({0}).", ["4xx"])
	if (kind === "http_5xx") return __("The provider reported an error ({0}).", ["5xx"])
	return __("The provider test failed.")
})

async function onSave(): Promise<void> {
	if (!doc.value) return
	saving.value = true
	error.value = null
	message.value = ""
	const body: ProviderDoc = { ...doc.value }
	// An empty value would delete the key on the server: send the placeholder or nothing, never "".
	if (newKey.value) body.api_key = newKey.value
	else if (isNew) delete body.api_key
	else body.api_key = PLACEHOLDER
	const saved = isNew ? await insertDoc(body, parse) : await save(body)
	saving.value = false
	if (!saved.ok) {
		error.value = saved.error
		return
	}
	newKey.value = ""
	message.value = __("Saved.")
	if (isNew) await router.replace(`/settings/providers/${encodeURIComponent(saved.data.name)}`)
}

async function onTest(): Promise<void> {
	if (!doc.value || isNew || anyChange.value) return
	testing.value = true
	result.value = null
	const r = await testProvider(doc.value.name)
	testing.value = false
	if (r.ok) {
		result.value = r.data
		askApproval.value = false
	} else {
		error.value = r.error
	}
}

async function onApproved(): Promise<void> {
	askApproval.value = false
	await reload()
}
</script>

<template>
	<section class="flex min-h-full flex-col">
		<div class="flex-1 p-8">
			<h1 class="mb-6 text-2xl font-semibold">{{ isNew ? __("Add provider") : __("Providers") }}</h1>
			<div v-if="state.status === 'loading' || state.status === 'idle'" aria-busy="true">
				<Skeleton class="h-8 w-64" />
			</div>
			<p v-else-if="state.status === 'error'" role="alert">{{ __("Could not load the provider.") }}</p>
			<form v-else-if="doc" class="flex max-w-xl flex-col gap-5" @submit.prevent="onSave">
				<FormControl v-model="doc.provider_name" :label="__('Name')" :disabled="!isNew" />
				<FormControl v-model="doc.kind" type="select" :label="__('Role')" :options="kindOptions" :disabled="!isNew" />
				<FormControl v-model="doc.base_url" :label="__('Base URL')" />
				<FormControl v-model="doc.model" :label="__('Model')" />
				<FormControl
					v-model="newKey"
					type="password"
					autocomplete="new-password"
					:label="__('API key')"
					:placeholder="isNew ? '' : PLACEHOLDER"
					:description="__('The key is stored encrypted and is never shown again. Leave the field as it is to keep it.')"
				/>
				<FormControl v-model.number="doc.price_in_per_1m" type="number" :label="__('Price in per 1M tokens')" />
				<FormControl v-model.number="doc.price_out_per_1m" type="number" :label="__('Price out per 1M tokens')" />
				<p>{{ __("The following data goes to this provider: {0}. Check that this fits your data protection rules.", [dataKinds]) }}</p>
				<p v-if="doc.approved_address" data-test="approved">
					{{ __("Approved private address: {0}", [doc.approved_address]) }}
				</p>
				<div v-if="!isNew" class="flex flex-col gap-2">
					<div>
						<Button :loading="testing" :disabled="anyChange || testing" data-test="test" @click="onTest">
							{{ __("Test connection") }}
						</Button>
					</div>
					<p v-if="anyChange" class="cp-muted text-sm">{{ __("Save first, the test uses the saved settings.") }}</p>
					<p v-if="result?.ok" role="status" data-test="ok">{{ __("The connection works.") }}</p>
					<p v-else-if="result" role="alert" data-test="test-error">{{ errorText }}</p>
					<Button
						v-if="result?.error_kind === 'address_not_allowed' && address"
						data-test="open-approval"
						@click="askApproval = true"
					>
						{{ __("Approve private address") }}
					</Button>
				</div>
				<p v-if="conflict" role="alert" class="font-semibold">
					{{ __("Someone else changed this. Reload to see the latest version.") }}
					<button type="button" class="underline" @click="reload">{{ __("Reload") }}</button>
				</p>
			</form>
		</div>
		<SettingsSaveBar
			v-if="doc"
			:dirty="anyChange"
			:saving="saving"
			:error="error"
			:message="message"
			@save="onSave"
			@reset="() => { reset(); newKey = '' }"
		/>
		<PrivateAddressApproval
			v-if="askApproval && doc && address"
			:provider="doc.name"
			:address="address"
			@approved="onApproved"
			@cancel="askApproval = false"
		/>
	</section>
</template>
