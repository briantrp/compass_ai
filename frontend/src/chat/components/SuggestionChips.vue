<script setup lang="ts">
import { ArrowUpRightIcon } from "lucide-vue-next"
import Suggestion from "@/components/ai-elements/suggestion/Suggestion.vue"
import Suggestions from "@/components/ai-elements/suggestion/Suggestions.vue"
import { __ } from "@/i18n/translate"

withDefaults(defineProps<{ variant?: "chips" | "rows" }>(), { variant: "chips" })
const emit = defineEmits<{ pick: [text: string] }>()

const examples = [
	__("What can you do?"),
	__("Show me my open tasks."),
	__("Find documents that mention a customer name."),
]
</script>

<template>
	<Suggestions :class="variant === 'rows' ? 'w-full flex-col items-stretch gap-2' : ''">
		<li v-for="example in examples" :key="example" :class="{ 'w-full': variant === 'rows' }">
			<Suggestion
				:suggestion="example"
				:class="variant === 'rows' ? 'w-full justify-between rounded-xl px-3 py-2 text-left font-normal' : 'font-normal'"
				@click="emit('pick', $event)"
			>
				{{ example }}
				<ArrowUpRightIcon v-if="variant === 'rows'" class="shrink-0 text-muted-foreground" aria-hidden="true" />
			</Suggestion>
		</li>
	</Suggestions>
</template>
