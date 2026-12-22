<script setup lang="ts">
import { onMounted, reactive, ref } from "vue"
import { Button, FormControl, Skeleton } from "frappe-ui"
import { listAuditEvents } from "@/api/admin"
import { __ } from "@/i18n/translate"
import type { AuditEventRow, AuditFilters } from "@/types/admin"
import type { LoadState } from "@/types/state"
import { actionLabel, actionOptions } from "@/utils/auditActions"

const empty: AuditFilters = { action: "", user: "", entity: "", from_date: "", to_date: "" }
const form = reactive<AuditFilters>({ ...empty })
// "Load more" must use the filters of the shown rows, not what was typed since
let applied: AuditFilters = { ...empty }
let latest = 0
const rows = ref<AuditEventRow[]>([])
const hasMore = ref(false)
const state = ref<LoadState>({ status: "idle" })

async function load(start: number): Promise<void> {
	const request = ++latest
	state.value = { status: "loading" }
	const result = await listAuditEvents(applied, start)
	if (request !== latest) return
	if (result.ok) {
		rows.value = start ? [...rows.value, ...result.data.items] : result.data.items
		hasMore.value = result.data.hasMore
		state.value = { status: "ready" }
	} else {
		state.value = { status: "error", error: result.error }
	}
}

function apply(): void {
	applied = { ...form }
	rows.value = []
	hasMore.value = false
	void load(0)
}

function reset(): void {
	Object.assign(form, empty)
	apply()
}

onMounted(apply)

const details = (row: AuditEventRow): string =>
	Object.keys(row.details).length ? JSON.stringify(row.details) : ""
</script>

<template>
	<section class="p-8">
		<h1 class="mb-6 text-2xl font-semibold">{{ __("Audit log") }}</h1>
		<form class="mb-6 flex flex-wrap items-end gap-3" data-test="filters" @submit.prevent="apply">
			<FormControl v-model="form.action" type="select" :label="__('Action')" :options="actionOptions" />
			<FormControl v-model="form.user" type="text" :label="__('User')" />
			<FormControl v-model="form.entity" type="text" :label="__('Record or type')" />
			<FormControl v-model="form.from_date" type="date" :label="__('From')" />
			<FormControl v-model="form.to_date" type="date" :label="__('To')" />
			<Button variant="solid" type="submit" data-test="apply">{{ __("Filter") }}</Button>
			<Button variant="ghost" type="button" data-test="reset" @click="reset">{{ __("Clear filters") }}</Button>
		</form>
		<p v-if="state.status === 'error'" role="alert" data-test="error">{{ __("Could not load the audit log.") }}</p>
		<p v-else-if="state.status === 'ready' && rows.length === 0" data-test="empty">{{ __("No events found.") }}</p>
		<div v-if="rows.length" class="overflow-x-auto">
			<table class="w-full text-left">
				<thead>
					<tr>
						<th scope="col" class="py-2">{{ __("Time") }}</th>
						<th scope="col">{{ __("Action") }}</th>
						<th scope="col">{{ __("User") }}</th>
						<th scope="col">{{ __("Record") }}</th>
						<th scope="col">{{ __("Details") }}</th>
					</tr>
				</thead>
				<tbody>
					<tr v-for="row in rows" :key="row.name" class="border-t cp-line align-top" data-test="row">
						<td class="whitespace-nowrap py-2 pr-3">{{ row.timestamp.slice(0, 19) }}</td>
						<td class="py-2 pr-3">{{ actionLabel(row.action) }}</td>
						<td class="py-2 pr-3">{{ row.user }}</td>
						<td class="py-2 pr-3">
							{{ row.entity_id }}
							<span class="cp-muted block text-sm">{{ row.entity }}</span>
						</td>
						<td class="break-all py-2 font-mono text-sm">{{ details(row) }}</td>
					</tr>
				</tbody>
			</table>
		</div>
		<div v-if="state.status === 'loading' && rows.length === 0" class="space-y-2" aria-busy="true">
			<Skeleton v-for="n in 3" :key="n" class="h-10 w-full" />
		</div>
		<Button
			v-if="hasMore"
			class="mt-4"
			:loading="state.status === 'loading'"
			data-test="more"
			@click="load(rows.length)"
		>
			{{ __("Load more") }}
		</Button>
	</section>
</template>
