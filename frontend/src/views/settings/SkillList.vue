<script setup lang="ts">
import AddLink from "@/components/shell/AddLink.vue"
import { computed, inject, onMounted, ref } from "vue"
import { RouterLink } from "vue-router"
import { Badge, Button, FormControl, Skeleton } from "frappe-ui"
import { listToolsSkills } from "@/api/admin"
import { listDocs } from "@/api/settings"
import { BOOT_KEY } from "@/composables/useBoot"
import { __ } from "@/i18n/translate"
import { isObj, type SkillRow, type ToolInfo } from "@/types/admin"
import type { LoadState } from "@/types/state"

const PAGE = 20
const boot = inject(BOOT_KEY, null)
const isAdmin = computed(() => boot?.value.status === "ready" && boot.value.boot.access.admin)
const scope = ref<"mine" | "all">(isAdmin.value ? "all" : "mine")
const rows = ref<SkillRow[]>([])
const hasMore = ref(false)
const state = ref<LoadState>({ status: "idle" })
const hookSkills = ref<ToolInfo[]>([])

const scopeOptions = [
	{ label: __("Mine"), value: "mine" },
	{ label: __("All"), value: "all" },
]

/** Frappe sets this cookie at login. The server still filters by `if_owner` itself. */
function currentUser(): string {
	const match = document.cookie.match(/(?:^|;\s*)user_id=([^;]*)/)
	return match?.[1] ? decodeURIComponent(match[1]) : ""
}

const parse = (r: unknown): SkillRow | null =>
	isObj(r) && typeof r.name === "string" ? (r as unknown as SkillRow) : null

async function load(reset = false): Promise<void> {
	if (reset) rows.value = []
	state.value = { status: "loading" }
	const result = await listDocs(
		"Compass Skill",
		{
			fields: ["name", "skill_name", "description", "origin", "owner"],
			filters: scope.value === "mine" ? { owner: currentUser() } : {},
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

onMounted(async () => {
	await load()
	if (isAdmin.value) {
		const r = await listToolsSkills()
		if (r.ok) hookSkills.value = r.data.filter((i) => i.kind === "skill" && i.origin !== "manual")
	}
})
</script>

<template>
	<section class="p-8">
		<div class="mb-6 flex items-center justify-between gap-4">
			<h1 class="text-2xl font-semibold">{{ __("Skills") }}</h1>
			<AddLink to="/settings/skills/new">{{ __("Add skill") }}</AddLink>
		</div>
		<div v-if="isAdmin" class="mb-4 max-w-xs">
			<FormControl v-model="scope" type="select" :label="__('Show')" :options="scopeOptions" @change="load(true)" />
		</div>
		<div v-if="state.status === 'loading' && rows.length === 0" class="space-y-2" aria-busy="true">
			<Skeleton v-for="n in 3" :key="n" class="h-10 w-full" />
		</div>
		<p v-else-if="state.status === 'error'" role="alert">{{ __("Could not load the skills.") }}</p>
		<p v-else-if="rows.length === 0 && hookSkills.length === 0" data-test="empty">{{ __("No skills yet.") }}</p>
		<table v-else class="w-full text-left">
			<thead>
				<tr>
					<th scope="col" class="py-2">{{ __("Name") }}</th>
					<th scope="col">{{ __("Origin") }}</th>
				</tr>
			</thead>
			<tbody>
				<tr v-for="row in rows" :key="row.name" class="border-t cp-line" data-test="row">
					<td class="py-2">
						<RouterLink :to="`/settings/skills/${encodeURIComponent(row.name)}`" class="underline">
							{{ row.skill_name }}
						</RouterLink>
						<span class="cp-muted block text-sm">{{ row.description }}</span>
					</td>
					<td><Badge theme="gray" :label="__('Compass Skill')" /></td>
				</tr>
				<tr v-for="s in hookSkills" :key="s.key" class="border-t cp-line" data-test="hook-row">
					<td class="py-2">
						<RouterLink :to="`/settings/skills/${encodeURIComponent('hook:' + s.origin + ':' + s.name)}`" class="underline">
							{{ s.name }}
						</RouterLink>
						<span class="cp-muted block text-sm">{{ s.description }}</span>
					</td>
					<td><Badge theme="blue" :label="s.origin" /></td>
				</tr>
			</tbody>
		</table>
		<Button v-if="hasMore" class="mt-4" data-test="more" @click="load()">{{ __("Load more") }}</Button>
	</section>
</template>
