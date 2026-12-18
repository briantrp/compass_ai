<script setup lang="ts">
defineProps<{
	title: string
	columns: { key: string; label: string }[]
	rows: Record<string, string | number | boolean | null>[]
}>()
</script>

<template>
	<section :aria-label="title">
		<h2 class="mb-2 text-lg font-semibold">{{ title }}</h2>
		<table class="w-full text-left">
			<thead>
				<tr>
					<th v-for="c in columns" :key="c.key" scope="col">{{ c.label }}</th>
				</tr>
			</thead>
			<tbody>
				<tr v-for="(row, i) in rows" :key="i" class="border-t cp-line">
					<td v-for="c in columns" :key="c.key" class="py-2">{{ row[c.key] ?? "" }}</td>
				</tr>
			</tbody>
		</table>
	</section>
</template>
