<script setup lang="ts">
import { ref, watch } from "vue"
import { Button, FormControl, Skeleton } from "frappe-ui"
import { getDoctypeFields } from "@/api/settings"
import DoctypePicker from "@/components/admin/DoctypePicker.vue"
import SettingsSaveBar from "@/components/admin/SettingsSaveBar.vue"
import { useSaveFlow } from "@/composables/useSaveFlow"
import { useSettingsDoc } from "@/composables/useSettingsDoc"
import { __ } from "@/i18n/translate"
import { parseDoc, type FieldInfo, type SettingsDoc } from "@/types/admin"

const { doc, state, dirty, save, reset } = useSettingsDoc<SettingsDoc>(
	"Compass Settings",
	"Compass Settings",
	parseDoc<SettingsDoc>("Compass Settings"),
)
const { saving, error, message, run } = useSaveFlow(save)

const doctype = ref("")
const field = ref("")
const fields = ref<FieldInfo[] | null>(null)
const verified = ref(true)
const formError = ref("")

watch(doctype, async (value) => {
	fields.value = null
	verified.value = true
	if (value.length < 3) return
	const result = await getDoctypeFields(value)
	if (result === null) verified.value = false
	else if (result.ok) fields.value = result.data
})

function add(): void {
	formError.value = ""
	if (!doc.value || !doctype.value || !field.value) return
	if (doc.value.field_blocks.some((r) => r.document_type === doctype.value && r.fieldname === field.value)) {
		formError.value = __("This field is already blocked.")
		return
	}
	doc.value.field_blocks.push({ document_type: doctype.value, fieldname: field.value })
	field.value = ""
}

function remove(index: number): void {
	doc.value?.field_blocks.splice(index, 1)
}
</script>

<template>
	<section class="flex min-h-full flex-col">
		<div class="flex-1 p-8">
			<h1 class="mb-6 text-2xl font-semibold">{{ __("Blocked fields") }}</h1>
			<div v-if="state.status !== 'ready'" aria-busy="true"><Skeleton class="h-10 w-full" /></div>
			<template v-else-if="doc">
				<table class="mb-6 w-full text-left">
					<thead>
						<tr>
							<th scope="col" class="py-2">{{ __("Document type") }}</th>
							<th scope="col">{{ __("Field") }}</th>
							<th scope="col"><span class="sr-only">{{ __("Actions") }}</span></th>
						</tr>
					</thead>
					<tbody>
						<tr class="border-t cp-line" data-test="fixed-row">
							<td class="py-2">{{ __("All documents") }}</td>
							<td>{{ __("All fields of type Password") }}</td>
							<td></td>
						</tr>
						<tr v-for="(row, i) in doc.field_blocks" :key="`${row.document_type}.${row.fieldname}`" class="border-t cp-line" data-test="block-row">
							<td class="py-2">{{ row.document_type }}</td>
							<td>{{ row.fieldname }}</td>
							<td>
								<Button variant="ghost" :aria-label="__('Remove {0}', [row.fieldname])" @click="remove(i)">
									{{ __("Remove") }}
								</Button>
							</td>
						</tr>
					</tbody>
				</table>
				<form class="flex max-w-xl flex-col gap-4" @submit.prevent="add">
					<DoctypePicker v-model="doctype" :label="__('Document type')" />
					<FormControl
						v-if="fields"
						v-model="field"
						type="select"
						:label="__('Field')"
						:options="[{ label: '', value: '' }, ...fields.map((f) => ({ label: `${f.label} (${f.fieldname})`, value: f.fieldname }))]"
					/>
					<template v-else>
						<FormControl v-model="field" :label="__('Field')" />
						<p v-if="!verified" class="cp-muted text-sm" data-test="unverified">
							{{ __("Not verified here. The server checks the name.") }}
						</p>
					</template>
					<p v-if="formError" role="alert" data-test="form-error">{{ formError }}</p>
					<div><Button type="submit" data-test="add">{{ __("Block field") }}</Button></div>
				</form>
			</template>
		</div>
		<SettingsSaveBar v-if="doc" :dirty="dirty" :saving="saving" :error="error" :message="message" @save="run" @reset="reset" />
	</section>
</template>
