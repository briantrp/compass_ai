<script setup lang="ts">
import { computed } from "vue"
import Tool from "@/components/ai-elements/tool/Tool.vue"
import ToolContent from "@/components/ai-elements/tool/ToolContent.vue"
import ToolHeader from "@/components/ai-elements/tool/ToolHeader.vue"
import ToolSection from "@/components/ai-elements/tool/ToolSection.vue"
import { __ } from "@/i18n/translate"

const props = defineProps<{
	name: string
	summary: string
	status: "pending" | "running" | "ok" | "error"
}>()

const isSkill = computed(() => props.name === "load_skill")
const readableName = computed(() => {
	const words = props.name.replace(/_/g, " ").trim()
	return words.charAt(0).toUpperCase() + words.slice(1)
})
const label = computed(() => (isSkill.value ? __("Skill loaded") : readableName.value))
// Never the result of the tool: only its name, a short argument summary and the state (AI-04).
const parameters = computed(() => JSON.stringify({ tool: props.name, input: props.summary }, null, 2))
const statusText = computed(() => {
	if (props.status === "pending") return __("Pending")
	if (props.status === "running") return __("Running")
	return props.status === "ok" ? __("Completed") : __("Error")
})
const resultText = computed(() => {
	if (props.status === "error") return __("The step failed.")
	return props.status === "ok" ? __("The step finished. Kai uses the data, it is not shown here.") : ""
})
</script>

<template>
	<Tool>
		<ToolHeader :title="label" :status="status" :skill="isSkill" :status-text="statusText" :badge="summary" />
		<ToolContent>
			<ToolSection :title="__('Parameters')">{{ parameters }}</ToolSection>
			<ToolSection v-if="resultText" :title="__('Result')" :error="status === 'error'">{{ resultText }}</ToolSection>
		</ToolContent>
	</Tool>
</template>
