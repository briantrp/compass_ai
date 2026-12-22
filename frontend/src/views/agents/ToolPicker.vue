<script setup lang="ts">
import { computed, onMounted, ref } from "vue"
import { listAgentTools } from "@/api/agents"
import { __ } from "@/i18n/translate"
import type { AgentTool } from "@/types/agents"

const selected = defineModel<string[]>({ required: true })
const tools = ref<AgentTool[]>([])
const failed = ref(false)

// a tool that is no longer offered stays visible, otherwise it could never be removed
const rows = computed<AgentTool[]>(() => {
	const known = new Set(tools.value.map((t) => t.name))
	const missing = selected.value.filter((n) => !known.has(n))
	return [...tools.value, ...missing.map((name) => ({ name, description: "", read_only: true }))]
})

function toggle(name: string, on: boolean): void {
	selected.value = on ? [...selected.value, name] : selected.value.filter((n) => n !== name)
}

onMounted(async () => {
	const result = await listAgentTools()
	if (result.ok) tools.value = result.data
	else failed.value = true
})
</script>

<template>
	<fieldset class="flex flex-col gap-2">
		<legend class="mb-1 text-sm font-medium">{{ __("Tools") }}</legend>
		<p v-if="failed" role="alert" class="text-sm">{{ __("Could not load the tools.") }}</p>
		<label
			v-for="tool in rows"
			:key="tool.name"
			:for="`agent-tool-${tool.name}`"
			class="flex items-start gap-2"
			data-test="tool"
		>
			<input
				:id="`agent-tool-${tool.name}`"
				type="checkbox"
				class="mt-1"
				:checked="selected.includes(tool.name)"
				@change="toggle(tool.name, ($event.target as HTMLInputElement).checked)"
			/>
			<span>
				{{ tool.name }}
				<span v-if="!tool.read_only" class="text-sm font-medium">({{ __("needs approval") }})</span>
				<span class="cp-muted block text-sm">{{ tool.description }}</span>
			</span>
		</label>
	</fieldset>
</template>
