<script setup lang="ts">
import { computed, onMounted, ref } from "vue"
import { Skeleton } from "frappe-ui"
import { getRun } from "@/api/agents"
import ChartBlock from "@/components/charts/ChartBlock.vue"
import { __ } from "@/i18n/translate"
import type { Run } from "@/types/agents"
import { splitCharts } from "@/utils/chartBlock"
import { docUrl } from "@/utils/links"
import { actionStatusText, citedParts, runErrorText, sourceName } from "./labels"

// The approval cards live in the chat entry: the way there is a normal page load.
const APPROVALS_URL = "/compass/approvals"

const props = defineProps<{ name: string }>()
const run = ref<Run | null>(null)
const failed = ref(false)
const segments = computed(() =>
	splitCharts(run.value?.result ?? "").map((segment) =>
		segment.kind === "text" ? { ...segment, parts: citedParts(segment.text, run.value?.sources ?? []) } : segment,
	),
)

onMounted(async () => {
	const result = await getRun(props.name)
	if (result.ok) run.value = result.data
	else failed.value = true
})
</script>

<template>
	<p v-if="failed" role="alert">{{ __("Could not load the run.") }}</p>
	<div v-else-if="!run" aria-busy="true"><Skeleton class="h-5 w-64" /></div>
	<div v-else class="flex flex-col gap-3 text-sm" data-test="run-detail">
		<p v-if="run.error" class="font-semibold">{{ runErrorText(run.error) }}</p>
		<div>
			<h3 class="font-medium">{{ __("Result") }}</h3>
			<div v-if="run.result" data-test="result">
				<template v-for="(segment, s) in segments" :key="s">
					<ChartBlock v-if="segment.kind === 'chart'" :chart="segment.chart" />
					<p v-else-if="segment.kind === 'text'" class="whitespace-pre-wrap break-words">
						<template v-for="(part, i) in segment.parts" :key="i">
							<a
								v-if="part.source"
								:href="docUrl(part.source.doctype, part.source.docname)"
								:aria-label="sourceName(part.source)"
								class="underline"
								target="_blank"
								rel="noopener noreferrer"
								>{{ part.text }}</a
							>
							<template v-else>{{ part.text }}</template>
						</template>
					</p>
				</template>
			</div>
			<p v-else class="cp-muted">{{ __("No result yet.") }}</p>
		</div>
		<div v-if="run.sources.length">
			<h3 class="font-medium">{{ __("Sources") }}</h3>
			<ul>
				<li v-for="source in run.sources" :key="source.n" data-test="source">
					<!-- a source the user may not read (any more) shows neither name nor link -->
					<a
						v-if="source.accessible"
						:href="docUrl(source.doctype, source.docname)"
						class="underline"
						target="_blank"
						rel="noopener noreferrer"
						>{{ sourceName(source) }}</a
					>
					<span v-else class="cp-muted">[{{ source.n }}] {{ __("Source no longer available") }}</span>
				</li>
			</ul>
		</div>
		<div v-if="run.actions.length">
			<h3 class="font-medium">{{ __("Proposed changes") }}</h3>
			<ul>
				<li v-for="action in run.actions" :key="action.name" data-test="action">
					{{ action.tool }}: {{ action.reference_doctype }} {{ action.reference_name }} ({{ actionStatusText(action.status) }})
				</li>
			</ul>
			<a v-if="run.actions.some((a) => a.status === 'pending')" :href="APPROVALS_URL" class="underline">
				{{ __("Open pending approvals") }}
			</a>
		</div>
		<div v-if="run.tool_log.length">
			<h3 class="font-medium">{{ __("Steps") }}</h3>
			<ul>
				<li v-for="(step, i) in run.tool_log" :key="i">
					{{ step.name }} {{ step.summary }} ({{ step.status === "ok" ? __("OK") : __("Error") }})
				</li>
			</ul>
		</div>
		<p class="cp-muted">{{ __("Tokens: {0} in, {1} out", [run.tokens_in, run.tokens_out]) }}</p>
	</div>
</template>
