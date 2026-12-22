<script setup lang="ts">
import { onMounted, ref } from "vue"
import { RouterLink } from "vue-router"
import { Badge, Button, Skeleton } from "frappe-ui"
import { listAgents } from "@/api/agents"
import AddLink from "@/components/shell/AddLink.vue"
import { __ } from "@/i18n/translate"
import type { AgentRow } from "@/types/agents"
import type { LoadState } from "@/types/state"
import { runErrorText, scheduleText, shortTime, statusText } from "./labels"

const rows = ref<AgentRow[]>([])
const hasMore = ref(false)
const state = ref<LoadState>({ status: "idle" })

async function load(): Promise<void> {
	state.value = { status: "loading" }
	const result = await listAgents(rows.value.length)
	if (!result.ok) {
		state.value = { status: "error", error: result.error }
		return
	}
	rows.value = [...rows.value, ...result.data.items]
	hasMore.value = result.data.hasMore
	state.value = { status: "ready" }
}

onMounted(load)
</script>

<template>
	<section class="p-8">
		<div class="mb-2 flex items-center justify-between gap-4">
			<h1 class="text-2xl font-semibold">{{ __("Agents") }}</h1>
			<AddLink to="/agents/new">{{ __("Add agent") }}</AddLink>
		</div>
		<p class="cp-muted mb-6 text-sm">
			{{ __("An agent runs on a schedule with your permissions. Changes it proposes wait for your approval.") }}
		</p>
		<div v-if="state.status === 'loading' && rows.length === 0" class="space-y-2" aria-busy="true">
			<Skeleton v-for="n in 3" :key="n" class="h-10 w-full" />
		</div>
		<p v-else-if="state.status === 'error'" role="alert">{{ __("Could not load the agents.") }}</p>
		<p v-else-if="rows.length === 0" data-test="empty">{{ __("No agents yet.") }}</p>
		<table v-else class="w-full text-left">
			<thead>
				<tr>
					<th scope="col" class="py-2">{{ __("Title") }}</th>
					<th scope="col">{{ __("Schedule") }}</th>
					<th scope="col">{{ __("State") }}</th>
					<th scope="col">{{ __("Last run") }}</th>
				</tr>
			</thead>
			<tbody>
				<tr v-for="row in rows" :key="row.name" class="border-t cp-line" data-test="row">
					<td class="py-2">
						<RouterLink :to="`/agents/${encodeURIComponent(row.name)}`" class="underline">{{ row.title }}</RouterLink>
						<span v-if="row.stopped_reason" class="block text-sm font-semibold">{{ runErrorText(row.stopped_reason) }}</span>
					</td>
					<td>{{ scheduleText(row.schedule) }}</td>
					<td><Badge :theme="row.enabled ? 'green' : 'gray'" :label="row.enabled ? __('Enabled') : __('Disabled')" /></td>
					<td>
						<template v-if="row.last_status">{{ statusText(row.last_status) }}</template>
						<template v-else>{{ __("Never") }}</template>
						<span v-if="row.last_run_on" class="cp-muted block text-sm">{{ shortTime(row.last_run_on) }}</span>
					</td>
				</tr>
			</tbody>
		</table>
		<Button v-if="hasMore" class="mt-4" data-test="more" @click="load">{{ __("Load more") }}</Button>
	</section>
</template>
