<script setup lang="ts">
import { ref } from "vue"
import { Button, Skeleton } from "frappe-ui"
import DoctypePicker from "@/components/admin/DoctypePicker.vue"
import SettingsSaveBar from "@/components/admin/SettingsSaveBar.vue"
import { useSaveFlow } from "@/composables/useSaveFlow"
import { useSettingsDoc } from "@/composables/useSettingsDoc"
import { __ } from "@/i18n/translate"
import { parseDoc, type SettingsDoc } from "@/types/admin"

const { doc, state, dirty, save, reset } = useSettingsDoc<SettingsDoc>(
	"Compass Settings",
	"Compass Settings",
	parseDoc<SettingsDoc>("Compass Settings"),
)
const { saving, error, message, run } = useSaveFlow(save)
const doctype = ref("")
const formError = ref("")

function add(): void {
	formError.value = ""
	if (!doc.value || !doctype.value) return
	if (doc.value.summary_doctypes.some((r) => r.document_type === doctype.value)) {
		formError.value = __("This document type is already in the list.")
		return
	}
	doc.value.summary_doctypes.push({ document_type: doctype.value })
	doctype.value = ""
}

function remove(index: number): void {
	doc.value?.summary_doctypes.splice(index, 1)
}
</script>

<template>
	<section class="flex min-h-full flex-col">
		<div class="flex-1 p-8">
			<h1 class="mb-6 text-2xl font-semibold">{{ __("Summaries") }}</h1>
			<p class="mb-4 max-w-xl">{{ __("Kai can summarise documents of every type except the ones listed here.") }}</p>
			<div v-if="state.status !== 'ready'" aria-busy="true"><Skeleton class="h-10 w-full" /></div>
			<template v-else-if="doc">
				<ul class="mb-6 max-w-xl">
					<li v-for="(row, i) in doc.summary_doctypes" :key="row.document_type" class="flex items-center justify-between border-t cp-line py-2" data-test="summary-row">
						{{ row.document_type }}
						<Button variant="ghost" :aria-label="__('Remove {0}', [row.document_type])" @click="remove(i)">
							{{ __("Remove") }}
						</Button>
					</li>
				</ul>
				<form class="flex max-w-xl flex-col gap-4" @submit.prevent="add">
					<DoctypePicker v-model="doctype" :label="__('Document type')" />
					<p v-if="formError" role="alert">{{ formError }}</p>
					<div><Button type="submit" data-test="add">{{ __("Add") }}</Button></div>
				</form>
			</template>
		</div>
		<SettingsSaveBar v-if="doc" :dirty="dirty" :saving="saving" :error="error" :message="message" @save="run" @reset="reset" />
	</section>
</template>
