<script setup lang="ts">
import { computed, onMounted, ref } from "vue"
import { useRoute, useRouter } from "vue-router"
import { FormControl, Skeleton } from "frappe-ui"
import { listToolsSkills } from "@/api/admin"
import type { ApiError } from "@/api/errors"
import { insertDoc } from "@/api/settings"
import SettingsSaveBar from "@/components/admin/SettingsSaveBar.vue"
import { useSettingsDoc } from "@/composables/useSettingsDoc"
import { __ } from "@/i18n/translate"
import { parseDoc, type SkillDoc } from "@/types/admin"

const DESCRIPTION_MAX = 300
const INSTRUCTIONS_MAX = 20000
const route = useRoute()
const router = useRouter()
const routeName = String(route.params.name ?? "new")
const isNew = routeName === "new"
const hookApp = routeName.startsWith("hook:") ? (routeName.split(":")[1] ?? "") : ""
const isHook = hookApp !== ""
const parse = parseDoc<SkillDoc>("Compass Skill")
const blank: SkillDoc = {
	doctype: "Compass Skill",
	name: "",
	modified: "",
	skill_name: "",
	description: "",
	instructions: "",
	origin: "manual",
}
// A hook skill has no document: the list from API-12 is its only source.
const { doc, state, dirty, conflict, save, reset, reload, adopt } = useSettingsDoc<SkillDoc>(
	"Compass Skill",
	routeName,
	parse,
	isNew || isHook ? blank : undefined,
)
const saving = ref(false)
const error = ref<ApiError | null>(null)
const message = ref("")

onMounted(async () => {
	if (!isHook) return
	const result = await listToolsSkills()
	const name = routeName.split(":").slice(2).join(":")
	const hit = result.ok ? result.data.find((i) => i.kind === "skill" && i.name === name) : undefined
	adopt({ ...blank, skill_name: name, description: hit?.description ?? "", origin: "hook" })
})

const readOnly = computed(() => isHook || doc.value?.origin === "hook")
const valid = computed(
	() =>
		!!doc.value &&
		doc.value.skill_name.trim() !== "" &&
		doc.value.description.trim() !== "" &&
		doc.value.description.length <= DESCRIPTION_MAX &&
		doc.value.instructions.trim() !== "" &&
		doc.value.instructions.length <= INSTRUCTIONS_MAX,
)

async function onSave(): Promise<void> {
	if (!doc.value || readOnly.value || !valid.value) return
	saving.value = true
	error.value = null
	message.value = ""
	const result = isNew ? await insertDoc(doc.value, parse) : await save()
	saving.value = false
	if (!result.ok) {
		error.value = result.error
		return
	}
	message.value = __("Saved.")
	if (isNew) await router.replace(`/settings/skills/${encodeURIComponent(result.data.name)}`)
}
</script>

<template>
	<section class="flex min-h-full flex-col">
		<div class="flex-1 p-8">
			<h1 class="mb-6 text-2xl font-semibold">{{ isNew ? __("Add skill") : __("Skills") }}</h1>
			<div v-if="state.status === 'loading' || state.status === 'idle'" aria-busy="true"><Skeleton class="h-10 w-64" /></div>
			<p v-else-if="state.status === 'error'" role="alert">{{ __("Could not load the skill.") }}</p>
			<form v-else-if="doc" class="flex max-w-2xl flex-col gap-5" @submit.prevent="onSave">
				<p v-if="readOnly" class="rounded border cp-line p-3" role="note" data-test="hook-banner">
					{{ __("This skill comes from the app {0} and cannot be edited here.", [hookApp]) }}
				</p>
				<p>{{ __("A skill runs with the permissions of the user who asks. It cannot give access to more data.") }}</p>
				<FormControl v-model="doc.skill_name" :label="__('Name')" :disabled="readOnly || !isNew" />
				<FormControl
					v-model="doc.description"
					type="textarea"
					:label="__('Description')"
					:disabled="readOnly"
					:description="__('{0} of {1} characters', [doc.description.length, DESCRIPTION_MAX])"
					:error="doc.description.length > DESCRIPTION_MAX ? __('The description is too long.') : ''"
				/>
				<FormControl
					v-if="!readOnly"
					v-model="doc.instructions"
					type="textarea"
					:rows="12"
					:label="__('Instructions')"
					:description="__('{0} of {1} characters', [doc.instructions.length, INSTRUCTIONS_MAX])"
					:error="doc.instructions.length > INSTRUCTIONS_MAX ? __('The instructions are too long.') : ''"
				/>
				<p v-if="conflict" role="alert" class="font-semibold">
					{{ __("Someone else changed this. Reload to see the latest version.") }}
					<button type="button" class="underline" @click="reload">{{ __("Reload") }}</button>
				</p>
			</form>
		</div>
		<SettingsSaveBar
			v-if="doc && !readOnly"
			:dirty="dirty && valid"
			:saving="saving"
			:error="error"
			:message="message"
			@save="onSave"
			@reset="reset"
		/>
	</section>
</template>
