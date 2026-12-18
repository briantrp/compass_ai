<script setup lang="ts">
import { computed } from "vue"
import { Task, TaskContent, TaskItem, TaskItemFile, TaskTrigger } from "@/components/ai-elements/task"
import { __ } from "@/i18n/translate"
import type { SourceItem } from "@/types/chat"
import ToolApproval from "./ToolApproval.vue"
import ToolChip from "./ToolChip.vue"

interface Step {
	approval?: "requested" | "accepted" | "rejected"
	callId: string
	name: string
	summary: string
	status: "pending" | "running" | "ok" | "error"
}

// All tool steps and the source search of one answer in one group, instead of loose cards.
const props = defineProps<{ tools: Step[]; sources: SourceItem[]; running: boolean; message: string }>()
const readable = computed(() => props.sources.filter((s): s is Extract<SourceItem, { accessible: true }> => s.accessible))
const title = computed(() => {
	if (props.running) return __("Kai is working: {0} steps", [props.tools.length])
	return props.tools.length === 1 ? __("1 step") : __("{0} steps", [props.tools.length])
})
</script>

<template>
	<Task v-if="tools.length" :default-open="running || tools.some((t) => t.approval === 'requested')" data-testid="turn-steps">
		<TaskTrigger :title="title" />
		<TaskContent>
			<TaskItem class="flex flex-col gap-1">
				<template v-for="tool in tools" :key="tool.callId">
					<ToolChip :name="tool.name" :summary="tool.summary" :status="tool.status" />
					<ToolApproval
						v-if="tool.approval"
						:message="message"
						:call-id="tool.callId"
						:name="tool.name"
						:summary="tool.summary"
						:approval="tool.approval"
					/>
				</template>
			</TaskItem>
			<TaskItem v-if="readable.length" class="flex flex-wrap items-center gap-1.5">
				<span>{{ __("Searched {0} sources", [readable.length]) }}</span>
				<TaskItemFile v-for="source in readable" :key="source.n">{{ source.doctype }} {{ source.docname }}</TaskItemFile>
			</TaskItem>
		</TaskContent>
	</Task>
</template>
