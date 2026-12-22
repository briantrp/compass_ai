<script setup lang="ts">
import { computed } from "vue"
import { __ } from "@/i18n/translate"
import type { ActionChange } from "@/types/actions"
import { displayValue } from "@/utils/actionValue"
import ActionRows from "./ActionRows.vue"

const props = defineProps<{ changes: ActionChange[] }>()
const fields = computed(() => props.changes.filter((c) => c.fieldtype !== "Table"))
const isNew = computed(() => fields.value.every((c) => c.old === ""))
</script>

<template>
	<!-- every change in full: nothing is cut or folded away before the user decides -->
	<div class="flex flex-col gap-2">
		<!-- a new document has nothing to compare with: one line per field -->
		<dl v-if="isNew && fields.length" class="divide-y rounded-lg border bg-background">
			<div v-for="change in fields" :key="change.fieldname" class="grid gap-x-3 px-2.5 py-1.5 sm:grid-cols-[10rem_1fr]">
				<dt class="text-muted-foreground">{{ change.label || change.fieldname }}</dt>
				<dd class="max-h-48 min-w-0 overflow-y-auto whitespace-pre-wrap break-words" data-testid="new">{{ displayValue(change.new) || __("(empty)") }}</dd>
			</div>
		</dl>
		<dl v-else-if="fields.length" class="divide-y rounded-lg border bg-background">
			<div v-for="change in fields" :key="change.fieldname" class="px-2.5 py-1.5">
				<dt class="text-xs font-medium text-muted-foreground">{{ change.label || change.fieldname }}</dt>
				<dd class="mt-0.5 grid gap-1 sm:grid-cols-2">
					<div class="min-w-0">
						<span class="block text-xs text-muted-foreground">{{ __("Old value") }}</span>
						<span class="block max-h-48 overflow-y-auto whitespace-pre-wrap break-words" data-testid="old">{{
							displayValue(change.old) || __("(empty)")
						}}</span>
					</div>
					<div class="min-w-0">
						<span class="block text-xs text-muted-foreground">{{ __("New value") }}</span>
						<span class="block max-h-48 overflow-y-auto whitespace-pre-wrap break-words font-medium" data-testid="new">{{
							displayValue(change.new) || __("(empty)")
						}}</span>
					</div>
				</dd>
			</div>
		</dl>
		<ActionRows v-for="change in changes.filter((c) => c.fieldtype === 'Table')" :key="change.fieldname" :change="change" />
	</div>
</template>
