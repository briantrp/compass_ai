<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue"
import { Button } from "frappe-ui"
import { listRuns } from "@/api/agents"
import type { ApiError } from "@/api/errors"
import { getRealtime } from "@/api/transport"
import { __ } from "@/i18n/translate"
import type { Page } from "@/types/admin"
import { WORKING, type RunRow } from "@/types/agents"
import type { LoadState } from "@/types/state"
import { shortTime, statusText } from "./labels"
import RunDetail from "./RunDetail.vue"

/** Published to the owner of a run by compass_ai.agents.events; the run itself is read through the API. */
const RUN_EVENT = "compass_ai:agent_run"
const POLL_MS = 5000
/** After a failed load the wait doubles up to this; after MAX_RETRIES the user has to press Reload. */
const MAX_WAIT_MS = 60_000
const MAX_RETRIES = 5

const props = defineProps<{ agent: string }>()
const rows = ref<RunRow[]>([])
const hasMore = ref(false)
const state = ref<LoadState>({ status: "idle" })
const openRun = ref("")
const announcement = ref("")
let timer: ReturnType<typeof setTimeout> | undefined
let alive = true
let token = 0
let loaded = false
let failures = 0
let loading = false
/** The server reported news while a load was under way, so its answer may already be old. */
let outdated = false

/** `first` starts again at the newest run, `more` appends the next page, `poll` updates the newest page. */
type Mode = "first" | "more" | "poll"

const working = (): boolean => rows.value.some((r) => WORKING.includes(r.status))

function withoutKnown(known: RunRow[], items: RunRow[]): RunRow[] {
	const names = new Set(known.map((r) => r.name))
	return items.filter((r) => !names.has(r.name))
}

/** The older runs that stay below a new first page. None when the two do not meet: a gap would be invisible. */
function olderThan(page: Page<RunRow>): RunRow[] {
	const last = page.items[page.items.length - 1]
	const at = rows.value.findIndex((r) => r.name === last?.name)
	return page.hasMore && at >= 0 ? withoutKnown(page.items, rows.value.slice(at + 1)) : []
}

function show(mode: Mode, page: Page<RunRow>): void {
	if (mode === "more") {
		// a run that started in the meantime moves the pages, so the next one can repeat a run
		rows.value = [...rows.value, ...withoutKnown(rows.value, page.items)]
		hasMore.value = page.hasMore
		return
	}
	const older = mode === "poll" ? olderThan(page) : []
	rows.value = [...page.items, ...older]
	// with older runs below, only the last loaded page knows whether there are more
	if (older.length === 0) hasMore.value = page.hasMore
}

function pollIn(ms: number): void {
	timer = setTimeout(() => void load("poll"), ms)
}

/** Waiting does not bring back a right or a session. */
const canRetry = (error: ApiError): boolean => error.code !== "permission" && error.code !== "session_expired"

function retryLater(mode: Mode, error: ApiError): void {
	if (!canRetry(error)) return
	// nothing to follow: the message stays until the user tries again
	if (mode === "more" && !working()) return
	if (failures >= MAX_RETRIES) return
	failures += 1
	pollIn(Math.min(POLL_MS * 2 ** failures, MAX_WAIT_MS))
}

async function load(mode: Mode = "first"): Promise<void> {
	clearTimeout(timer)
	loading = true
	outdated = false
	const mine = ++token
	if (mode !== "poll") {
		failures = 0
		// a poll keeps the state, otherwise every retry would announce the same error again
		state.value = { status: "loading" }
	}
	const result = await listRuns(props.agent, mode === "more" ? rows.value.length : 0)
	// a newer load or a closed page wins
	if (!alive || mine !== token) return
	loading = false
	if (!result.ok) {
		state.value = { status: "error", error: result.error }
		if (outdated && canRetry(result.error)) void load("poll")
		else retryLater(mode, result.error)
		return
	}
	failures = 0
	const before = rows.value[0]
	const loadedBefore = loaded
	loaded = true
	show(mode, result.data)
	state.value = { status: "ready" }
	const newest = rows.value[0]
	// not on the first load: only a change is news for a screen reader
	if (loadedBefore && newest && (newest.name !== before?.name || newest.status !== before.status))
		announcement.value = `${shortTime(newest.creation)} ${statusText(newest.status)}`
	if (outdated) void load("poll")
	else if (working()) pollIn(POLL_MS)
}

/** A load under way is not replaced: that would drop the page Load more is waiting for. */
function refresh(): void {
	if (loading) outdated = true
	else void load("poll")
}

function onRunEvent(payload: unknown): void {
	if (typeof payload !== "object" || payload === null) return
	if ((payload as { agent?: unknown }).agent === props.agent) refresh()
}

// polling stays as the fallback for a browser without a socket
const realtime = getRealtime()
const offEvent = realtime.subscribe(RUN_EVENT, onRunEvent)
// events sent while the socket was away are lost
const offReconnect = realtime.onReconnect(refresh)

onMounted(() => void load())
onBeforeUnmount(() => {
	alive = false
	offEvent()
	offReconnect()
	clearTimeout(timer)
})
defineExpose({ reload: () => load() })
</script>

<template>
	<section aria-labelledby="runs-title">
		<div class="mb-2 flex items-center justify-between gap-4">
			<h2 id="runs-title" class="text-lg font-semibold">{{ __("Run history") }}</h2>
			<Button variant="subtle" data-test="reload-runs" @click="load()">{{ __("Reload") }}</Button>
		</div>
		<p role="status" class="sr-only" data-test="run-news">{{ announcement }}</p>
		<p v-if="state.status === 'error'" role="alert">{{ __("Could not load the runs.") }}</p>
		<p v-else-if="rows.length === 0 && state.status === 'ready'">{{ __("No runs yet.") }}</p>
		<!-- a failed reload keeps the runs that are already on the page -->
		<ul v-if="rows.length">
			<li v-for="row in rows" :key="row.name" class="border-t cp-line py-2" data-test="run">
				<button
					type="button"
					class="flex w-full justify-between gap-4 text-left"
					:aria-expanded="openRun === row.name"
					@click="openRun = openRun === row.name ? '' : row.name"
				>
					<span class="underline">{{ shortTime(row.creation) }}</span>
					<span>{{ statusText(row.status) }}</span>
				</button>
				<!-- the key reloads the detail when the run moves on -->
				<RunDetail v-if="openRun === row.name" :key="`${row.name}:${row.status}`" :name="row.name" class="mt-2" />
			</li>
		</ul>
		<Button v-if="hasMore" class="mt-4" @click="load('more')">{{ __("Load more") }}</Button>
	</section>
</template>
