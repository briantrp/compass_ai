<script setup lang="ts">
import Reasoning from "@/components/ai-elements/reasoning/Reasoning.vue"
import ReasoningContent from "@/components/ai-elements/reasoning/ReasoningContent.vue"
import ReasoningSteps from "./ReasoningSteps.vue"
import ReasoningTrigger from "@/components/ai-elements/reasoning/ReasoningTrigger.vue"

// open and growing while the model thinks, one closed line "Thinking" as soon as the answer starts or ends
defineProps<{ text: string; streaming: boolean }>()
</script>

<template>
	<Reasoning v-if="text" :is-streaming="streaming">
		<ReasoningTrigger />
		<ReasoningContent>
			<ReasoningSteps :text="text" :streaming="streaming" />
		</ReasoningContent>
	</Reasoning>
</template>
