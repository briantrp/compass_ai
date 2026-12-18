<script setup lang="ts">
import { computed } from "vue"
import { CircleDotIcon, CircleIcon } from "lucide-vue-next"
import { ChainOfThought, ChainOfThoughtStep } from "@/components/ai-elements/chain-of-thought"
import Shimmer from "@/components/ai-elements/shimmer/Shimmer.vue"
import { splitReasoning } from "@/chat/reasoningSteps"

// The thinking text of Kai as a chain of steps; while it streams the last step is the active one.
const props = defineProps<{ text: string; streaming: boolean }>()
const steps = computed(() => splitReasoning(props.text))
</script>

<template>
	<ChainOfThought default-open class="max-h-56 max-w-none overflow-y-auto border-l-2 pl-3">
		<ChainOfThoughtStep
			v-for="(step, index) in steps"
			:key="index"
			:status="streaming && index === steps.length - 1 ? 'active' : 'complete'"
			:label="step.label"
			:description="step.description"
			class="whitespace-pre-wrap"
		>
			<template #icon>
				<CircleDotIcon v-if="streaming && index === steps.length - 1" class="size-4" aria-hidden="true" />
				<CircleIcon v-else class="size-4" aria-hidden="true" />
			</template>
		</ChainOfThoughtStep>
		<Shimmer v-if="streaming && steps.length === 0" class="text-sm">{{ text }}</Shimmer>
	</ChainOfThought>
</template>
