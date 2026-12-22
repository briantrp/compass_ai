<script setup lang="ts">
import { computed } from "vue"
import ChartBlock from "@/components/charts/ChartBlock.vue"
import type { SourceItem } from "@/types/chat"
import { splitCharts } from "@/utils/chartBlock"
import MessageContent from "./MessageContent.vue"

const props = defineProps<{ text: string; sources: SourceItem[] }>()
const emit = defineEmits<{ source: [n: number] }>()
const parts = computed(() => splitCharts(props.text))
</script>

<template>
	<template v-for="(part, i) in parts" :key="i">
		<ChartBlock v-if="part.kind === 'chart'" :chart="part.chart" />
		<div v-else-if="part.kind === 'pending'" class="h-24 animate-pulse rounded-md bg-muted" aria-busy="true"></div>
		<MessageContent v-else :text="part.text" :sources="sources" @source="emit('source', $event)" />
	</template>
</template>
