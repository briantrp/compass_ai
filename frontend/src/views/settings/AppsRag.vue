<script setup lang="ts">
import { computed, onMounted, ref } from "vue"
import { Badge, Skeleton, Switch } from "frappe-ui"
import { getOpsOverview, listApps, reindex } from "@/api/admin"
import { getDoc } from "@/api/settings"
import ReindexConfirm from "@/components/admin/ReindexConfirm.vue"
import SettingsSaveBar from "@/components/admin/SettingsSaveBar.vue"
import { useSaveFlow } from "@/composables/useSaveFlow"
import { useSettingsDoc } from "@/composables/useSettingsDoc"
import { __ } from "@/i18n/translate"
import { parseDoc, type AppInfo, type ProviderDoc, type SettingsDoc } from "@/types/admin"
import { reindexSignature } from "@/utils/signature"

const { doc, state, dirty, save, reset, reload } = useSettingsDoc<SettingsDoc>(
	"Compass Settings",
	"Compass Settings",
	parseDoc<SettingsDoc>("Compass Settings"),
)
const { saving, error, message, run } = useSaveFlow(save)
const apps = ref<AppInfo[]>([])
const pending = ref<Record<string, number>>({})
const signature = ref<string | null>(null)
const askReindex = ref(false)
const reindexError = ref("")

onMounted(async () => {
	const [a, ops] = await Promise.all([listApps(), getOpsOverview("today")])
	if (a.ok) apps.value = a.data.filter((x) => x.installed)
	if (ops.ok) {
		for (const row of ops.data.index) pending.value[row.app] = (pending.value[row.app] ?? 0) + row.pending
	}
})

const documents = computed(() => Object.values(pending.value).reduce((a, b) => a + b, 0))
const noEmbedding = computed(() => !doc.value?.embedding_provider)

type SwitchField = "rag_enabled" | "records_enabled"

function enabled(app: string, field: SwitchField = "rag_enabled"): boolean {
	return !!doc.value?.apps.find((r) => r.app === app)?.[field]
}

function toggle(app: string, on: boolean, field: SwitchField = "rag_enabled"): void {
	if (!doc.value) return
	const row = doc.value.apps.find((r) => r.app === app)
	if (row) row[field] = on ? 1 : 0
	else doc.value.apps.push({ app, rag_enabled: 0, records_enabled: 0, [field]: on ? 1 : 0 })
}

function indexLabel(app: string): string {
	if (!enabled(app)) return __("Off")
	const n = pending.value[app]
	return n ? __("Indexing ({0} open)", [n]) : __("Up to date")
}

async function openReindex(): Promise<void> {
	const name = doc.value?.embedding_provider
	signature.value = null
	if (name) {
		const p = await getDoc("Compass Provider", name, parseDoc<ProviderDoc>("Compass Provider"))
		if (p.ok) signature.value = reindexSignature(p.data.name, p.data.model, p.data.embedding_dimension || null)
	}
	askReindex.value = true
}

async function confirmReindex(sig: string): Promise<void> {
	const result = await reindex({ signature: sig })
	askReindex.value = false
	if (result.ok) await reload()
	else reindexError.value = result.error.message || __("Could not start the rebuild.")
}
</script>

<template>
	<section class="flex min-h-full flex-col">
		<div class="flex-1 p-8">
			<h1 class="mb-6 text-2xl font-semibold">{{ __("Apps and knowledge") }}</h1>
			<div v-if="state.status !== 'ready'" class="space-y-2" aria-busy="true"><Skeleton class="h-10 w-full" /></div>
			<template v-else-if="doc">
				<p v-if="noEmbedding" class="mb-4" data-test="no-embedding">
					{{ __("Knowledge needs an embedding provider. Add one under Providers first.") }}
				</p>
				<div v-if="doc.rag_state === 'needs_reindex'" class="mb-4" role="status">
					<p>{{ __("The embedding provider or model changed. The search index must be rebuilt.") }}</p>
					<button type="button" class="underline" data-test="open-reindex" @click="openReindex">
						{{ __("Rebuild the search index") }}
					</button>
				</div>
				<p v-if="reindexError" role="alert">{{ reindexError }}</p>
				<p class="mb-4" data-test="records-help">
					{{ __("Records: Kai reads documents of this app when asked, from the open page and in summaries, always within the user's own rights. Off: Kai cannot read any record of the app, even if the user may. Knowledge: the app is indexed for search.") }}
				</p>
				<table class="w-full text-left">
					<thead>
						<tr>
							<th scope="col" class="py-2">{{ __("App") }}</th>
							<th scope="col">{{ __("Use in knowledge") }}</th>
							<th scope="col">{{ __("Kai may read records") }}</th>
							<th scope="col">{{ __("Index") }}</th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="app in apps" :key="app.app" class="border-t cp-line" data-test="app-row">
							<td class="py-2">{{ app.title || app.app }}</td>
							<td>
								<Switch
									:label="__('Use {0} in knowledge', [app.title || app.app])"
									:model-value="enabled(app.app)"
									@update:model-value="(v: boolean) => toggle(app.app, v)"
								/>
							</td>
							<td>
								<Switch
									:label="__('Kai may read records of {0}', [app.title || app.app])"
									:model-value="enabled(app.app, 'records_enabled')"
									@update:model-value="(v: boolean) => toggle(app.app, v, 'records_enabled')"
								/>
							</td>
							<td><Badge theme="gray" :label="indexLabel(app.app)" /></td>
						</tr>
					</tbody>
				</table>
			</template>
		</div>
		<SettingsSaveBar v-if="doc" :dirty="dirty" :saving="saving" :error="error" :message="message" @save="run" @reset="reset" />
		<ReindexConfirm
			v-if="askReindex"
			:signature="signature"
			:documents="documents"
			@confirm="confirmReindex"
			@cancel="askReindex = false"
		/>
	</section>
</template>
