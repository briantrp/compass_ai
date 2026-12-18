<script setup lang="ts">
import AddLink from "@/components/shell/AddLink.vue"
import { onMounted, ref } from "vue"
import { RouterLink } from "vue-router"
import { Badge, Button, Skeleton } from "frappe-ui"
import { listDocs } from "@/api/settings"
import { __ } from "@/i18n/translate"
import { isObj, type ProviderRow } from "@/types/admin"
import type { LoadState } from "@/types/state"

const PAGE = 20
const rows = ref<ProviderRow[]>([])
const hasMore = ref(false)
const state = ref<LoadState>({ status: "idle" })

const parse = (r: unknown): ProviderRow | null =>
	isObj(r) && typeof r.name === "string" ? (r as unknown as ProviderRow) : null

async function load(): Promise<void> {
	state.value = { status: "loading" }
	const result = await listDocs(
		"Compass Provider",
		{
			fields: ["name", "provider_name", "kind", "model", "last_test_ok", "last_test_at", "last_test_error_kind"],
			start: rows.value.length,
			pageLength: PAGE,
		},
		parse,
	)
	if (result.ok) {
		rows.value = [...rows.value, ...result.data.items]
		hasMore.value = result.data.hasMore
		state.value = { status: "ready" }
	} else {
		state.value = { status: "error", error: result.error }
	}
}

onMounted(load)

function badge(row: ProviderRow): { label: string; theme: "green" | "red" | "gray" } {
	if (row.last_test_ok) return { label: __("Connection works"), theme: "green" }
	if (row.last_test_at) return { label: __("Connection failed"), theme: "red" }
	return { label: __("Not tested"), theme: "gray" }
}
</script>

<template>
	<section class="p-8">
		<div class="mb-6 flex items-center justify-between gap-4">
			<h1 class="text-2xl font-semibold">{{ __("Providers") }}</h1>
			<AddLink to="/settings/providers/new">{{ __("Add provider") }}</AddLink>
		</div>
		<div v-if="state.status === 'loading' && rows.length === 0" class="space-y-2" aria-busy="true">
			<Skeleton v-for="n in 3" :key="n" class="h-10 w-full" />
		</div>
		<div v-else-if="state.status === 'error'" role="alert">{{ __("Could not load the providers.") }}</div>
		<div v-else-if="rows.length === 0" data-test="empty">
			<p class="mb-3">{{ __("No provider is set up yet.") }}</p>
			<AddLink to="/settings/providers/new">{{ __("Add provider") }}</AddLink>
		</div>
		<table v-else class="w-full text-left">
			<thead>
				<tr>
					<th scope="col" class="py-2">{{ __("Name") }}</th>
					<th scope="col">{{ __("Role") }}</th>
					<th scope="col">{{ __("Model") }}</th>
					<th scope="col">{{ __("Test") }}</th>
				</tr>
			</thead>
			<tbody>
				<tr v-for="row in rows" :key="row.name" class="border-t cp-line" data-test="row">
					<td class="py-2">
						<RouterLink :to="`/settings/providers/${encodeURIComponent(row.name)}`" class="underline">
							{{ row.provider_name }}
						</RouterLink>
					</td>
					<td>{{ row.kind === "chat" ? __("Chat") : __("Embedding") }}</td>
					<td>{{ row.model }}</td>
					<td><Badge :theme="badge(row).theme" :label="badge(row).label" /></td>
				</tr>
			</tbody>
		</table>
		<Button v-if="hasMore" class="mt-4" :loading="state.status === 'loading'" data-test="more" @click="load">
			{{ __("Load more") }}
		</Button>
	</section>
</template>
