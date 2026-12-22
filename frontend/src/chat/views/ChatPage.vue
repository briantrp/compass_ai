<script setup lang="ts">
import { computed, ref, watch, provide } from "vue"
import { useRoute, useRouter } from "vue-router"
import { getRealtime, transportLang } from "@/api/transport"
import { FIX_KEY } from "@/chat/components/fixAction"
import ChatComposer from "@/chat/components/ChatComposer.vue"
import ChatNotice from "@/chat/components/ChatNotice.vue"
import ContextBar from "@/chat/components/ContextBar.vue"
import DataFlowNote from "@/chat/components/DataFlowNote.vue"
import EmptyChat from "@/chat/components/EmptyChat.vue"
import MessageList from "@/chat/components/MessageList.vue"
import SuggestionChips from "@/chat/components/SuggestionChips.vue"
import UsageContext from "@/chat/components/UsageContext.vue"
import { useActions } from "@/composables/useActions"
import { useBoot } from "@/composables/useBoot"
import { useChatStream } from "@/composables/useChatStream"
import { useSendQueue } from "@/composables/useSendQueue"
import SendQueue from "@/chat/components/SendQueue.vue"
import { useUserName } from "@/composables/useUserName"
import { __ } from "@/i18n/translate"
import { useChatStore } from "@/stores/chat"
import type { BootData } from "@/types/boot"

const route = useRoute()
const router = useRouter()
const store = useChatStore()
const userName = useUserName()
const bootState = useBoot()
const boot = computed<BootData | null>(() => (bootState.value.status === "ready" ? bootState.value.boot : null))

const composer = ref<InstanceType<typeof ChatComposer> | null>(null)

const provider = ref<string | null>(null)
const stream = useChatStream({
	provider,
	realtime: getRealtime(),
	conversation: computed(() => store.activeId),
	onCreated: (id) => void router.replace(`/chat/${id}`),
})

const proposals = useActions({
	realtime: getRealtime(),
	conversation: computed(() => store.activeId),
	stream: stream.state,
})

watch(
	() => route.params.conversation,
	(id) => store.select(typeof id === "string" && id ? id : null),
	{ immediate: true },
)

const isStart = computed(() => store.messages.length === 0 && store.messageState.status !== "loading")
const running = computed(() => stream.state.value.status === "waiting" || stream.state.value.status === "streaming")
const active = computed(() => store.conversations.find((c) => c.name === store.activeId) ?? null)
const context = computed(() => {
	const c = active.value
	return c && c.context_doctype && c.context_name && c.context_accessible
		? { doctype: c.context_doctype, name: c.context_name, title: c.context_name }
		: null
})
const contextGone = computed(() => !!active.value?.context_doctype && !active.value.context_accessible)

const limitReached = computed(() => {
	const limit = boot.value?.limit
	return !!limit && limit.max > 0 && limit.used >= limit.max
})
const disabledReason = computed<string | null>(() => {
	if (!boot.value || boot.value.ai_state !== "active") return __("AI is off.")
	if (limitReached.value) {
		const at = new Date(boot.value.limit?.resets_at ?? "").toLocaleString(transportLang())
		return __("Your daily AI limit is reached. You can ask again from {0}.", [at])
	}
	return null
})
const ragText = computed<string | null>(() => {
	switch (boot.value?.rag) {
		case "off_no_app":
			return __("Knowledge from your apps is off: no app is switched on for it.")
		case "off_no_embedding":
			return __("Knowledge from your apps is off: no embedding provider is set up.")
		case "off_no_vector":
			return __("Knowledge from your apps is off: this database has no vector support.")
		case "reindexing":
			return __("Knowledge from your apps is off: the search index is being rebuilt.")
		case "off_stale_index":
			return __("Knowledge from your apps is off: the search index is out of date.")
		default:
			return null
	}
})
// One calm status line instead of one announcement per token (NFR-02)
const liveText = computed(() => {
	const status = stream.state.value.status
	if (status === "waiting") return __("Kai is thinking")
	if (status === "streaming") return __("Kai is answering")
	return status === "done" ? __("Answer finished") : ""
})

const queue = useSendQueue(stream.state, (text) => stream.send(text))

async function onSend(text: string): Promise<void> {
	if (running.value) {
		queue.add(text)
		composer.value?.clear()
		return
	}
	await stream.send(text, undefined, () => composer.value?.clear())
}

function onSource(n: number): void {
	document.getElementById(`source-${n}`)?.scrollIntoView({ block: "nearest" })
}

// a failed proposal card sends its repair request like any typed message
provide(FIX_KEY, (text: string) => void onSend(text))
</script>

<template>
	<section class="flex h-full min-w-0 flex-col" :aria-label="__('Chat')">
		<header class="flex h-12 shrink-0 items-center pl-14 pr-4 group-has-[[data-state=expanded]]/sidebar-wrapper:pl-4">
			<h1 class="truncate font-sans text-sm font-medium" :class="isStart ? 'text-muted-foreground' : 'text-foreground'">
				{{ active?.title ?? __("Chat") }}
			</h1>
			<div v-if="boot?.limit && boot.limit.max > 0" class="ml-auto"><UsageContext :limit="boot.limit" /></div>
		</header>
		<ContextBar :context="context" :unavailable="contextGone" />
		<ChatNotice v-if="ragText" kind="rag" :text="ragText" />
		<ChatNotice v-if="limitReached && disabledReason" kind="limit" :text="disabledReason" />
		<ChatNotice v-if="stream.resyncing.value" kind="reconnecting" :text="__('Connection lost. Loading the saved answer.')" />
		<!-- one composer for both views: it sits in the middle at the start and drops to the bottom with the first message -->
		<div class="flex min-h-0 flex-1 flex-col" :class="{ 'justify-center pb-16': isStart }">
			<EmptyChat v-if="isStart" :name="userName" class="mb-6" />
			<MessageList
				v-else
				:messages="store.messages"
				:stream="stream.state.value"
				:state="store.messageState"
				:actions="proposals.actions.value"
				@action="proposals.upsert"
				@retry="stream.retry"
				@source="onSource"
			/>
			<p v-if="stream.sendError.value" role="alert" class="mx-auto w-full max-w-3xl px-6 pb-1 text-sm text-destructive">{{ stream.sendError.value }}</p>
			<p v-if="proposals.failed.value" role="alert" class="mx-auto w-full max-w-3xl px-6 pb-1 text-sm text-destructive">{{ __("Proposed changes could not be loaded. Reload the page.") }}</p>
			<p class="sr-only" role="status" aria-live="polite">{{ liveText }}</p>
			<div class="mx-auto w-full max-w-3xl px-4 pb-1">
				<SendQueue :items="queue.items.value" @remove="queue.remove" />
				<ChatComposer
					ref="composer"
					:disabled="!!disabledReason"
					:disabled-reason="disabledReason"
					:streaming="running"
					:stopping="stream.stopping.value"
					v-model:provider="provider"
					:providers="boot?.chat_providers ?? []"
					:max-chars="boot?.max_message_chars ?? 4000"
					@send="onSend"
					@stop="stream.stop"
				/>
				<SuggestionChips v-if="isStart && !disabledReason" class="mt-4" @pick="onSend" />
			</div>
			<DataFlowNote :provider="boot?.provider ?? null" />
		</div>
	</section>
</template>
