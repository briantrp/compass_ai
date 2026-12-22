<script setup lang="ts">
import { onMounted, ref, watch } from "vue"
import { Button, Skeleton } from "frappe-ui"
import { getOpsOverview } from "@/api/admin"
import OpsTable from "@/components/admin/OpsTable.vue"
import { __ } from "@/i18n/translate"
import type { OpsData, Period } from "@/types/admin"
import type { LoadState } from "@/types/state"

const period = ref<Period>("7d")
const data = ref<OpsData | null>(null)
const state = ref<LoadState>({ status: "idle" })

const periods: { value: Period; label: string }[] = [
	{ value: "today", label: __("Today") },
	{ value: "7d", label: __("7 days") },
	{ value: "30d", label: __("30 days") },
]

async function load(): Promise<void> {
	state.value = { status: "loading" }
	const result = await getOpsOverview(period.value)
	if (result.ok) {
		data.value = result.data
		state.value = { status: "ready" }
	} else {
		state.value = { status: "error", error: result.error }
	}
}

onMounted(load)
watch(period, load)

function testLabel(p: OpsData["providers"][number]): string {
	if (p.last_test_ok === null) return p.kind ? __("Not tested") : "" // a deleted provider has no test state
	return p.last_test_ok ? __("Works") : __("Failed")
}

function isEmpty(d: OpsData): boolean {
	return d.providers.length + d.tools.length + d.index.length + d.usage.length === 0
}
</script>

<template>
	<section class="p-8">
		<div class="mb-6 flex flex-wrap items-center justify-between gap-4">
			<h1 class="text-2xl font-semibold">{{ __("Operations") }}</h1>
			<div role="group" :aria-label="__('Period')" class="flex gap-2">
				<Button
					v-for="p in periods"
					:key="p.value"
					:variant="period === p.value ? 'solid' : 'subtle'"
					:aria-pressed="period === p.value"
					:data-test="`period-${p.value}`"
					@click="period = p.value"
				>
					{{ p.label }}
				</Button>
				<Button variant="ghost" data-test="refresh" @click="load">{{ __("Refresh") }}</Button>
			</div>
		</div>
		<div v-if="state.status === 'loading' && !data" class="space-y-2" aria-busy="true">
			<Skeleton v-for="n in 3" :key="n" class="h-10 w-full" />
		</div>
		<p v-else-if="state.status === 'error'" role="alert" data-test="error">{{ __("Could not load the overview.") }}</p>
		<p v-else-if="data && isEmpty(data)" data-test="empty">{{ __("Nothing to show for this period.") }}</p>
		<div v-else-if="data" class="flex flex-col gap-8">
			<OpsTable
				v-if="data.providers.length"
				:title="__('Providers')"
				:columns="[
					{ key: 'provider', label: __('Provider') },
					{ key: 'test', label: __('Last test') },
					{ key: 'errors_today', label: __('Errors today') },
					{ key: 'errors_period', label: __('Errors in period') },
				]"
				:rows="data.providers.map((p) => ({ ...p, test: testLabel(p) }))"
			/>
			<OpsTable
				v-if="data.tools.length"
				:title="__('Tools')"
				:columns="[
					{ key: 'tool', label: __('Tool') },
					{ key: 'errors_today', label: __('Errors today') },
					{ key: 'errors_period', label: __('Errors in period') },
				]"
				:rows="data.tools"
			/>
			<OpsTable
				v-if="data.index.length"
				:title="__('Index')"
				:columns="[
					{ key: 'app', label: __('App') },
					{ key: 'doctype', label: __('Document type') },
					{ key: 'pending', label: __('Pending') },
					{ key: 'failed', label: __('Failed') },
					{ key: 'last_error_kind', label: __('Last error') },
				]"
				:rows="data.index"
			/>
			<OpsTable
				v-if="data.usage.length"
				:title="__('Usage')"
				:columns="[
					{ key: 'date', label: __('Date') },
					{ key: 'tokens_in', label: __('Tokens in') },
					{ key: 'tokens_out', label: __('Tokens out') },
					{ key: 'errors', label: __('Errors') },
				]"
				:rows="data.usage"
			/>
		</div>
	</section>
</template>
