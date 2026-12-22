import { computed, onBeforeUnmount, onMounted, ref } from "vue"
import { onBeforeRouteLeave } from "vue-router"
import { getAgent, saveAgent } from "@/api/agents"
import type { ApiError } from "@/api/errors"
import { __ } from "@/i18n/translate"
import type { Agent, AgentInput } from "@/types/agents"
import type { LoadState } from "@/types/state"

const blank = (): AgentInput => ({ title: "", instructions: "", tools: [], schedule: "daily", enabled: false })

const toInput = ({ title, instructions, tools, schedule, enabled }: Agent): AgentInput => ({
	title,
	instructions,
	tools: [...tools],
	schedule,
	enabled,
})

/** One agent being created or edited. Warns before unsaved edits are lost. */
export function useAgentForm(routeName: string) {
	const name = ref(routeName === "new" ? null : routeName)
	const form = ref<AgentInput>(blank())
	const stoppedReason = ref("")
	const state = ref<LoadState>({ status: "idle" })
	const saving = ref(false)
	const error = ref<ApiError | null>(null)
	const message = ref("")
	const stored = ref(JSON.stringify(blank()))
	const dirty = computed(() => JSON.stringify(form.value) !== stored.value)

	function adopt(agent: Agent): void {
		name.value = agent.name
		form.value = toInput(agent)
		stored.value = JSON.stringify(form.value)
		stoppedReason.value = agent.stopped_reason
	}

	async function load(): Promise<void> {
		if (!name.value) {
			state.value = { status: "ready" }
			return
		}
		state.value = { status: "loading" }
		const result = await getAgent(name.value)
		if (result.ok) adopt(result.data)
		state.value = result.ok ? { status: "ready" } : { status: "error", error: result.error }
	}

	/** True when the server stored the agent. */
	async function save(): Promise<boolean> {
		saving.value = true
		error.value = null
		message.value = ""
		const result = await saveAgent(name.value, form.value)
		saving.value = false
		if (result.ok) {
			adopt(result.data)
			message.value = __("Saved.")
		} else error.value = result.error
		return result.ok
	}

	function reset(): void {
		form.value = JSON.parse(stored.value) as AgentInput
	}

	/** A deleted agent has nothing left to lose. */
	function discard(): void {
		stored.value = JSON.stringify(form.value)
	}

	const leave = (event: BeforeUnloadEvent): void => {
		if (dirty.value) event.preventDefault()
	}
	onMounted(() => {
		window.addEventListener("beforeunload", leave)
		void load()
	})
	onBeforeUnmount(() => window.removeEventListener("beforeunload", leave))
	onBeforeRouteLeave(() => !dirty.value || window.confirm(__("You have unsaved changes. Leave anyway?")))

	return { name, form, stoppedReason, state, dirty, saving, error, message, save, reset, discard }
}
