<script setup lang="ts">
import { computed } from "vue"
import type { ActionChange } from "@/types/actions"
import { displayValue } from "@/utils/actionValue"

const props = defineProps<{ change: ActionChange }>()
const rows = computed(() => (Array.isArray(props.change.new) ? (props.change.new as Record<string, unknown>[]) : []))
</script>

<template>
	<!-- wide tables scroll inside the card: no column is hidden before the user decides -->
	<div class="max-h-64 overflow-auto rounded-md border bg-background">
		<table class="w-full text-left text-sm">
			<caption class="p-2 text-left text-xs font-semibold text-foreground">{{ change.label || change.fieldname }}</caption>
			<thead>
				<tr class="border-b">
					<th v-for="column in change.columns" :key="column.fieldname" scope="col" class="px-2 py-1 text-xs font-semibold text-muted-foreground">
						{{ column.label || column.fieldname }}
					</th>
				</tr>
			</thead>
			<tbody>
				<tr v-for="(row, index) in rows" :key="index" class="border-b last:border-0">
					<td v-for="column in change.columns" :key="column.fieldname" class="whitespace-pre-wrap break-words px-2 py-1 align-top">
						{{ displayValue(row[column.fieldname]) }}
					</td>
				</tr>
			</tbody>
		</table>
	</div>
</template>
