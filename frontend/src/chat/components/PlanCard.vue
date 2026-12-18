<script setup lang="ts">
import { computed } from "vue"
import { CheckCircle2Icon, CircleIcon } from "lucide-vue-next"
import { Plan, PlanContent, PlanDescription, PlanHeader, PlanTitle, PlanTrigger } from "@/components/ai-elements/plan"
import { __ } from "@/i18n/translate"
import type { PlanItem } from "@/chat/plan"

// A task list in the answer of Kai, drawn as a plan card with progress. Labels are plain text (no HTML).
const props = defineProps<{ items: PlanItem[]; streaming: boolean }>()
const doneCount = computed(() => props.items.filter((item) => item.done).length)
</script>

<template>
	<Plan default-open :is-streaming="false" class="my-2" data-testid="plan-card">
		<PlanHeader>
			<div class="space-y-1">
				<PlanTitle>{{ __("Plan") }}</PlanTitle>
				<PlanDescription>{{ __("{0} of {1} done", [doneCount, items.length]) }}</PlanDescription>
			</div>
			<PlanTrigger />
		</PlanHeader>
		<PlanContent>
			<ul class="space-y-1.5 text-sm">
				<li v-for="(item, index) in items" :key="index" class="flex items-start gap-2">
					<CheckCircle2Icon v-if="item.done" class="mt-0.5 size-4 shrink-0 text-success" aria-hidden="true" />
					<CircleIcon v-else class="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
					<span :class="item.done ? 'text-muted-foreground line-through' : ''">{{ item.label }}</span>
					<span class="sr-only">{{ item.done ? __("Done") : __("Open") }}</span>
				</li>
			</ul>
		</PlanContent>
	</Plan>
</template>
