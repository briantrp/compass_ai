<script setup lang="ts">
import { computed, ref } from "vue"
import { useRoute, useRouter } from "vue-router"
import { Button, FormControl, Skeleton } from "frappe-ui"
import { deleteAgent, runAgent } from "@/api/agents"
import SettingsSaveBar from "@/components/admin/SettingsSaveBar.vue"
import { __ } from "@/i18n/translate"
import { SCHEDULES } from "@/types/agents"
import AgentRuns from "./AgentRuns.vue"
import { runErrorText, scheduleText } from "./labels"
import ToolPicker from "./ToolPicker.vue"
import { useAgentForm } from "./useAgentForm"

const TITLE_MAX = 100
const INSTRUCTIONS_MAX = 8000

const route = useRoute()
const router = useRouter()
const { name, form, stoppedReason, state, dirty, saving, error, message, save, reset, discard } = useAgentForm(
	String(route.params.name ?? "new"),
)
const runs = ref<InstanceType<typeof AgentRuns> | null>(null)
const starting = ref(false)
const actionError = ref("")
const scheduleOptions = SCHEDULES.map((value) => ({ value, label: scheduleText(value) }))

const valid = computed(
	() =>
		form.value.title.trim() !== "" &&
		form.value.title.length <= TITLE_MAX &&
		form.value.instructions.trim() !== "" &&
		form.value.instructions.length <= INSTRUCTIONS_MAX,
)

async function onSave(): Promise<void> {
	if (!valid.value || !dirty.value) return
	const isNew = name.value === null
	if ((await save()) && isNew) await router.replace(`/agents/${encodeURIComponent(name.value!)}`)
}

/** The server message starts with a short code such as "run_active: ". */
const serverText = (text: string, fallback: string): string => text.replace(/^[a-z_]+:\s*/, "") || fallback

async function onRun(): Promise<void> {
	if (!name.value) return
	starting.value = true
	actionError.value = ""
	const result = await runAgent(name.value)
	starting.value = false
	if (!result.ok) actionError.value = serverText(result.error.message, __("Could not start the run."))
	await runs.value?.reload()
}

async function onDelete(): Promise<void> {
	if (!name.value || !window.confirm(__("Delete this agent and its run history?"))) return
	actionError.value = ""
	const result = await deleteAgent(name.value)
	if (!result.ok) {
		actionError.value = serverText(result.error.message, __("Could not delete the agent."))
		return
	}
	discard()
	await router.push("/agents")
}
</script>

<template>
	<section class="flex min-h-full flex-col">
		<div class="flex-1 p-8">
			<h1 class="mb-6 text-2xl font-semibold">{{ name ? __("Agent") : __("Add agent") }}</h1>
			<div v-if="state.status === 'loading' || state.status === 'idle'" aria-busy="true"><Skeleton class="h-10 w-64" /></div>
			<p v-else-if="state.status === 'error'" role="alert">{{ __("Could not load the agent.") }}</p>
			<div v-else class="flex max-w-2xl flex-col gap-8">
				<form class="flex flex-col gap-5" @submit.prevent="onSave">
					<p v-if="stoppedReason" role="note" class="rounded border cp-line p-3" data-test="stopped">
						{{ __("This agent was switched off.") }} {{ runErrorText(stoppedReason) }}
					</p>
					<p>{{ __("The instructions and the data the tools read are sent to the chat provider.") }}</p>
					<FormControl
						v-model="form.title"
						required
						:label="__('Title')"
						:error="form.title.length > TITLE_MAX ? __('The title is too long.') : ''"
					/>
					<FormControl
						v-model="form.instructions"
						type="textarea"
						required
						:rows="10"
						:label="__('Instructions')"
						:description="__('{0} of {1} characters', [form.instructions.length, INSTRUCTIONS_MAX])"
						:error="form.instructions.length > INSTRUCTIONS_MAX ? __('The instructions are too long.') : ''"
					/>
					<ToolPicker v-model="form.tools" />
					<FormControl v-model="form.schedule" type="select" :label="__('Schedule')" :options="scheduleOptions" />
					<label for="agent-enabled" class="flex items-center gap-2">
						<input id="agent-enabled" v-model="form.enabled" type="checkbox" data-test="enabled" />
						{{ __("Enabled: run on this schedule") }}
					</label>
				</form>
				<template v-if="name">
					<div class="flex flex-wrap items-center gap-3">
						<Button variant="solid" :loading="starting" :disabled="starting || dirty" data-test="run-now" @click="onRun">
							{{ __("Run now") }}
						</Button>
						<Button variant="subtle" theme="red" data-test="delete" @click="onDelete">{{ __("Delete agent") }}</Button>
						<p v-if="dirty" class="cp-muted text-sm">{{ __("Save your changes before a run.") }}</p>
						<p v-if="actionError" role="alert" class="text-sm font-semibold">{{ actionError }}</p>
					</div>
					<AgentRuns ref="runs" :agent="name" />
				</template>
			</div>
		</div>
		<SettingsSaveBar
			v-if="state.status === 'ready'"
			:dirty="dirty && valid"
			:saving="saving"
			:error="error"
			:message="message"
			@save="onSave"
			@reset="reset"
		/>
	</section>
</template>
