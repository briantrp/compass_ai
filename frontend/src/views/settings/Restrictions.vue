<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue"
import { Button, FormControl, Skeleton } from "frappe-ui"
import { listToolsSkills } from "@/api/admin"
import {
	addRestriction,
	listRestrictions,
	listRoles,
	removeRestriction,
	type Restriction,
	type RestrictionType,
} from "@/api/restrictions"
import { getDoctypeFields } from "@/api/settings"
import DoctypePicker from "@/components/admin/DoctypePicker.vue"
import { __ } from "@/i18n/translate"
import type { FieldInfo } from "@/types/admin"
import type { LoadState } from "@/types/state"

const PAGE = 50
const rules = ref<Restriction[]>([])
const hasMore = ref(false)
const state = ref<LoadState>({ status: "idle" })
const roles = ref<string[]>([])
const tools = ref<string[]>([])

const role = ref("")
const kind = ref<RestrictionType>("Tool")
const tool = ref("")
const doctype = ref("")
const field = ref("")
const fields = ref<FieldInfo[] | null>(null)
const busy = ref(false)
const formError = ref("")

const kindLabels: Record<RestrictionType, string> = {
	Tool: __("Tool"),
	Write: __("Changing documents"),
	Field: __("Field"),
}
const kindOptions = (Object.keys(kindLabels) as RestrictionType[]).map((value) => ({ value, label: kindLabels[value] }))
const options = (values: string[]) => [{ label: "", value: "" }, ...values.map((v) => ({ label: v, value: v }))]
const fieldOptions = computed(() => [
	{ label: "", value: "" },
	...(fields.value ?? []).map((f) => ({ label: `${f.label} (${f.fieldname})`, value: f.fieldname })),
])
const complete = computed(() => {
	if (!role.value) return false
	if (kind.value === "Tool") return Boolean(tool.value)
	return Boolean(doctype.value && (kind.value === "Write" || field.value))
})

function target(rule: Restriction): string {
	if (rule.restriction_type === "Tool") return rule.tool ?? ""
	return rule.fieldname ? `${rule.document_type}: ${rule.fieldname}` : (rule.document_type ?? "")
}

watch(doctype, async (value) => {
	fields.value = null
	field.value = ""
	if (value.length < 3) return
	const result = await getDoctypeFields(value)
	if (result?.ok && value === doctype.value) fields.value = result.data
})

async function load(reset = false): Promise<void> {
	if (reset) rules.value = []
	state.value = { status: "loading" }
	const result = await listRestrictions(rules.value.length, PAGE)
	if (!result.ok) {
		state.value = { status: "error", error: result.error }
		return
	}
	rules.value = [...rules.value, ...result.data.items]
	hasMore.value = result.data.hasMore
	state.value = { status: "ready" }
}

async function add(): Promise<void> {
	if (!complete.value || busy.value) return
	busy.value = true
	formError.value = ""
	const result = await addRestriction({
		role: role.value,
		restriction_type: kind.value,
		tool: kind.value === "Tool" ? tool.value : null,
		document_type: kind.value === "Tool" ? null : doctype.value,
		fieldname: kind.value === "Field" ? field.value : null,
	})
	busy.value = false
	if (!result.ok) {
		formError.value = result.error.message || __("Could not save.")
		return
	}
	field.value = ""
	await load(true)
}

async function remove(rule: Restriction): Promise<void> {
	formError.value = ""
	const result = await removeRestriction(rule.name)
	if (result.ok) await load(true)
	else formError.value = result.error.message || __("Could not save.")
}

onMounted(async () => {
	const [, roleList, toolList] = await Promise.all([load(), listRoles(), listToolsSkills()])
	if (roleList.ok) roles.value = roleList.data
	if (toolList.ok) tools.value = toolList.data.filter((i) => i.kind === "tool").map((i) => i.name)
})
</script>

<template>
	<section class="p-8">
		<h1 class="mb-2 text-2xl font-semibold">{{ __("Restrictions") }}</h1>
		<p class="cp-muted mb-6 max-w-2xl text-sm">
			{{ __("Rules take something away from a role and never grant anything. One role with a rule is enough, also for System Manager. Changes apply at once.") }}
		</p>
		<div v-if="state.status === 'loading' && rules.length === 0" aria-busy="true"><Skeleton class="h-10 w-full" /></div>
		<p v-else-if="state.status === 'error'" role="alert">{{ __("Could not load the restrictions.") }}</p>
		<p v-else-if="rules.length === 0" class="mb-6" data-test="empty">{{ __("No restrictions yet.") }}</p>
		<table v-else class="mb-6 w-full text-left">
			<thead>
				<tr>
					<th scope="col" class="py-2">{{ __("Role") }}</th>
					<th scope="col">{{ __("Denied") }}</th>
					<th scope="col">{{ __("Target") }}</th>
					<th scope="col"><span class="sr-only">{{ __("Actions") }}</span></th>
				</tr>
			</thead>
			<tbody>
				<tr v-for="rule in rules" :key="rule.name" class="border-t cp-line" data-test="rule-row">
					<td class="py-2">{{ rule.role }}</td>
					<td>{{ kindLabels[rule.restriction_type] }}</td>
					<td>{{ target(rule) }}</td>
					<td>
						<Button variant="ghost" :aria-label="__('Remove {0}', [`${rule.role}: ${target(rule)}`])" @click="remove(rule)">
							{{ __("Remove") }}
						</Button>
					</td>
				</tr>
			</tbody>
		</table>
		<Button v-if="hasMore" class="mb-6" data-test="more" @click="load()">{{ __("Load more") }}</Button>
		<form class="flex max-w-xl flex-col gap-4" @submit.prevent="add">
			<FormControl v-model="role" type="select" :label="__('Role')" :options="options(roles)" data-test="role" />
			<FormControl v-model="kind" type="select" :label="__('Denied')" :options="kindOptions" data-test="kind" />
			<FormControl v-if="kind === 'Tool'" v-model="tool" type="select" :label="__('Tool')" :options="options(tools)" data-test="tool" />
			<DoctypePicker v-else v-model="doctype" :label="__('Document type')" />
			<template v-if="kind === 'Field'">
				<FormControl v-if="fields" v-model="field" type="select" :label="__('Field')" :options="fieldOptions" />
				<FormControl v-else v-model="field" :label="__('Field')" />
			</template>
			<p v-if="formError" role="alert" data-test="form-error">{{ formError }}</p>
			<div><Button type="submit" :disabled="!complete || busy" data-test="add">{{ __("Add restriction") }}</Button></div>
		</form>
	</section>
</template>
