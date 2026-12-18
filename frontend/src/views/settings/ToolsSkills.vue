<script setup lang="ts">
import { computed, onMounted, ref } from "vue"
import { Badge, FormControl, Skeleton, Switch } from "frappe-ui"
import { listToolsSkills } from "@/api/admin"
import SettingsSaveBar from "@/components/admin/SettingsSaveBar.vue"
import { useSaveFlow } from "@/composables/useSaveFlow"
import { useSettingsDoc } from "@/composables/useSettingsDoc"
import { __ } from "@/i18n/translate"
import { parseDoc, type SettingsDoc, type ToolInfo } from "@/types/admin"
import { originOf, upsertRow } from "@/utils/rows"
import type { LoadState } from "@/types/state"

const { doc, state, dirty, save, reset } = useSettingsDoc<SettingsDoc>(
	"Compass Settings",
	"Compass Settings",
	parseDoc<SettingsDoc>("Compass Settings"),
)
const { saving, error, message, run } = useSaveFlow(save)
const items = ref<ToolInfo[]>([])
const listState = ref<LoadState>({ status: "loading" })
const kind = ref("")

onMounted(async () => {
	const result = await listToolsSkills()
	if (result.ok) {
		items.value = result.data
		listState.value = { status: "ready" }
	} else {
		listState.value = { status: "error", error: result.error }
	}
})

const OWN = ["compass", "manual"]
const kindOptions = [
	{ label: __("All"), value: "" },
	{ label: __("Tools"), value: "tool" },
	{ label: __("Skills"), value: "skill" },
]
const visible = computed(() => items.value.filter((i) => !kind.value || i.kind === kind.value))

/** Foreign apps manage their own tools. The server refuses changes too (PERM-05). */
function ownerApp(item: ToolInfo): string | null {
	const origin = originOf(item.key)?.app ?? item.origin
	return OWN.includes(origin) ? null : origin
}

function isOn(item: ToolInfo): boolean {
	const row = doc.value?.tool_overrides.find((r) => r.tool_key === item.key)
	return row ? !!row.enabled : item.enabled
}

/** Always writes an explicit row, never deletes one. */
function toggle(item: ToolInfo, on: boolean): void {
	if (!doc.value) return
	const current = doc.value.tool_overrides.map((r) => ({ ...r, key: r.tool_key }))
	const name = current.find((r) => r.key === item.key)?.name
	const next = upsertRow(current, { key: item.key, name, tool_key: item.key, enabled: (on ? 1 : 0) as 0 | 1 })
	doc.value.tool_overrides = next.map((r) => ({ name: r.name, tool_key: r.tool_key, enabled: r.enabled }))
}
</script>

<template>
	<section class="flex min-h-full flex-col">
		<div class="flex-1 p-8">
			<h1 class="mb-6 text-2xl font-semibold">{{ __("Tools and skills") }}</h1>
			<div v-if="state.status !== 'ready' || listState.status === 'loading'" aria-busy="true"><Skeleton class="h-10 w-full" /></div>
			<p v-else-if="listState.status === 'error'" role="alert">{{ __("Could not load the tools.") }}</p>
			<template v-else-if="doc">
				<div class="mb-4 max-w-xs">
					<FormControl v-model="kind" type="select" :label="__('Show')" :options="kindOptions" />
				</div>
				<table class="w-full text-left">
					<thead>
						<tr>
							<th scope="col" class="py-2">{{ __("Name") }}</th>
							<th scope="col">{{ __("Kind") }}</th>
							<th scope="col">{{ __("Origin") }}</th>
							<th scope="col">{{ __("On") }}</th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="item in visible" :key="item.key" class="border-t cp-line" data-test="tool-row">
							<td class="py-2">
								{{ item.name }}
								<span class="cp-muted block text-sm">{{ item.description }}</span>
							</td>
							<td>{{ item.kind === "skill" ? __("Skill") : __("Tool") }}</td>
							<td>
								<Badge theme="gray" :label="ownerApp(item) ?? __('Compass')" />
								<Badge v-if="item.state === 'unsupported'" theme="amber" :label="__('Not supported')" />
							</td>
							<td>
								<span :title="ownerApp(item) ? __('Managed by {0}.', [ownerApp(item) ?? '']) : undefined">
									<Switch
										:label="isOn(item) ? __('On') : __('Off')"
										:model-value="isOn(item)"
										:disabled="ownerApp(item) !== null || item.state === 'unsupported'"
										@update:model-value="(v: boolean) => toggle(item, v)"
									/>
								</span>
							</td>
						</tr>
					</tbody>
				</table>
			</template>
		</div>
		<SettingsSaveBar v-if="doc" :dirty="dirty" :saving="saving" :error="error" :message="message" @save="run" @reset="reset" />
	</section>
</template>
