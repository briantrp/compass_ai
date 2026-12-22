<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue"
import type { ChartSpec } from "@/utils/chartBlock"

// the colours live in styles/tokens.css; the library wants their values, not the variables
const paletteOf = (el: Element) =>
	[1, 2, 3, 4, 5].map((n) => getComputedStyle(el).getPropertyValue(`--cp-chart-${n}`).trim()).filter(Boolean)

const props = defineProps<{ chart: ChartSpec }>()
const host = ref<HTMLElement | null>(null)
let drawn: { destroy?: () => void } | null = null
let gone = false

onMounted(async () => {
	// lazy: only an answer with a chart pays for the library
	const { Chart } = await import("frappe-charts") // it adds its own styles
	if (gone || !host.value) return
	drawn = new Chart(host.value, {
		type: props.chart.type,
		height: 280,
		// names under the bars are slanted, else the library cuts them to two letters
		axisOptions: { xAxisLabelRotation: 40 },
		colors: paletteOf(host.value),
		data: { labels: props.chart.labels, datasets: props.chart.datasets.map((d) => ({ ...d, values: [...d.values] })) },
	}) as { destroy?: () => void }
})

onBeforeUnmount(() => {
	gone = true
	drawn?.destroy?.()
})
</script>

<template>
	<figure class="cp-chart my-2 min-w-0">
		<figcaption v-if="chart.title" class="text-sm font-semibold">{{ chart.title }}</figcaption>
		<div ref="host" aria-hidden="true"></div>
		<!-- the same numbers for screen readers -->
		<table class="sr-only">
			<thead>
				<tr>
					<th></th>
					<th v-for="(set, i) in chart.datasets" :key="i" scope="col">{{ set.name }}</th>
				</tr>
			</thead>
			<tbody>
				<tr v-for="(label, row) in chart.labels" :key="row">
					<th scope="row">{{ label }}</th>
					<td v-for="(set, i) in chart.datasets" :key="i">{{ set.values[row] }}</td>
				</tr>
			</tbody>
		</table>
	</figure>
</template>

<style>
/* the library sets its colours on :root; here they follow the theme of the page */
.cp-chart {
	--charts-label-color: currentColor;
	--charts-muted-color: currentColor;
	--charts-axis-line-color: rgb(127 127 127 / 0.35);
}
</style>
