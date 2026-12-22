<script setup lang="ts">
import { ClipboardCheckIcon, HistoryIcon, Maximize2Icon, RotateCcwIcon, XIcon } from "lucide-vue-next"
import { computed, onBeforeUnmount, onMounted, ref, toRef, watch, provide } from "vue"
import { loadBoot } from "@/api/chat"
import { connectRealtime } from "@/api/realtime"
import { Button } from "@/chat/ui/button"
import { FIX_KEY } from "@/chat/components/fixAction"
import ChatComposer from "@/chat/components/ChatComposer.vue"
import SendQueue from "@/chat/components/SendQueue.vue"
import { useSendQueue } from "@/composables/useSendQueue"
import PageContextChip from "@/chat/components/PageContextChip.vue"
import { contextKey } from "@/chat/pageContext"
import ConversationList from "@/chat/components/ConversationList.vue"
import DataFlowNote from "@/chat/components/DataFlowNote.vue"
import EmptyChat from "@/chat/components/EmptyChat.vue"
import MessageList from "@/chat/components/MessageList.vue"
import SuggestionChips from "@/chat/components/SuggestionChips.vue"
import KaiAvatar from "@/components/kai/KaiAvatar.vue"
import { kaiStateFor } from "@/components/kai/kaiState"
import { useActions } from "@/composables/useActions"
import { useChatStream } from "@/composables/useChatStream"
import { useConversations } from "@/composables/useConversations"
import type { BootState } from "@/composables/useBoot"
import { __ } from "@/i18n/translate"
import { useChatStore } from "@/stores/chat"
import type { BootTransport } from "@/types/boot"

const props = defineProps<{
	transport: BootTransport
	context: { doctype: string; name: string } | null
}>()
const emit = defineEmits<{ close: []; navigate: [url: string] }>()

const boot = ref<BootState>({ status: "loading" })
const showHistory = ref(false)
const composer = ref<InstanceType<typeof ChatComposer> | null>(null)
const store = useChatStore()
const conversations = useConversations()
// the desk branch reuses frappe.realtime, so this opens no second socket
const realtime = connectRealtime(props.transport)
const conversation = toRef(store, "activeId")
const provider = ref<string | null>(null)
const chat = useChatStream({ realtime, conversation, provider })
const proposals = useActions({ realtime, conversation, stream: chat.state })
const kai = computed(() => kaiStateFor(chat.state.value))

const bootData = computed(() => (boot.value.status === "ready" ? boot.value.boot : null))
const blocked = computed(() => {
	const data = bootData.value
	if (!data) return __("Chat could not be started")
	if (!data.can_chat) return __("AI is off.")
	if (data.limit && data.limit.used >= data.limit.max) return __("Your daily AI limit is reached.")
	return null
})
// The chip follows the page. Removing it holds for this document; another page brings it back.
const dismissed = ref("")
const pageContext = computed(() => (props.context && contextKey(props.context) !== dismissed.value ? props.context : null))
const contextHint = computed(() => {
	if (!pageContext.value) return null
	if (chat.contextStatus.value === "not_permitted") return __("Kai may not read this document. The question is sent without it.")
	if (chat.contextStatus.value === "not_found") return __("This document could not be found. The question is sent without it.")
	return null
})
watch(
	() => contextKey(props.context),
	() => chat.resetContextStatus(),
)

onMounted(async () => {
	const result = await loadBoot()
	boot.value = result.ok ? { status: "ready", boot: result.data } : { status: "failed" }
	if (conversations.state.value.status === "idle") void store.loadFirstPage()
})
onBeforeUnmount(() => realtime.close())

function newConversation(): void {
	store.select(null)
	showHistory.value = false
}

function pick(id: string | null): void {
	store.select(id)
	showHistory.value = false
}

function openFullPage(): void {
	const id = store.activeId
	emit("navigate", id ? `/compass/chat/${encodeURIComponent(id)}` : "/compass/chat")
}

const queue = useSendQueue(chat.state, (text) => chat.send(text, undefined, undefined, pageContext.value))
const running = computed(() => chat.state.value.status === "waiting" || chat.state.value.status === "streaming")

function send(text: string): void {
	if (running.value) {
		queue.add(text)
		composer.value?.clear()
		return
	}
	// the field is emptied as soon as the server accepted the question, not when the answer ends
	// per question: the page the user is on now, or null when the chip was removed
	void chat.send(text, undefined, () => composer.value?.clear(), pageContext.value)
}

// a failed proposal card sends its repair request like any typed message
provide(FIX_KEY, (text: string) => void send(text))
</script>

<template>
	<div class="cp-panel">
		<header class="flex items-center gap-2 border-b bg-secondary/60 py-3 pl-4 pr-3">
			<KaiAvatar :state="kai" size="sm" />
			<div class="min-w-0 flex-1 leading-tight">
				<p class="font-heading text-sm font-semibold text-foreground">Kai</p>
				<p class="truncate text-xs text-muted-foreground">{{ __("Your assistant for this site") }}</p>
			</div>
			<Button variant="ghost" size="icon" :aria-label="__('New conversation')" :title="__('New conversation')" @click="newConversation">
				<RotateCcwIcon aria-hidden="true" />
			</Button>
			<Button
				variant="ghost"
				size="icon"
				:aria-label="__('History')"
				:title="__('History')"
				:aria-expanded="showHistory"
				@click="showHistory = !showHistory"
			>
				<HistoryIcon aria-hidden="true" />
			</Button>
			<Button
				variant="ghost"
				size="icon"
				:aria-label="__('Pending approvals')"
				:title="__('Pending approvals')"
				@click="emit('navigate', '/compass/approvals')"
			>
				<ClipboardCheckIcon aria-hidden="true" />
			</Button>
			<Button variant="ghost" size="icon" :aria-label="__('Open full page')" :title="__('Open full page')" @click="openFullPage">
				<Maximize2Icon aria-hidden="true" />
			</Button>
			<Button variant="ghost" size="icon" :aria-label="__('Close Kai')" :title="__('Close Kai')" @click="emit('close')">
				<XIcon aria-hidden="true" />
			</Button>
		</header>
		<div class="flex min-h-0 flex-1 flex-col">
			<ConversationList
				v-if="showHistory"
				:items="conversations.items.value"
				:active-id="store.activeId"
				:state="conversations.state.value"
				:has-more="conversations.hasMore.value"
				@select="pick"
				@remove="conversations.remove"
				@load-more="conversations.loadMore"
			/>
			<template v-else>
				<MessageList
					v-if="store.messages.length > 0 || chat.state.value.status !== 'idle'"
					:messages="store.messages"
					:stream="chat.state.value"
					:state="store.messageState"
					:actions="proposals.actions.value"
					@action="proposals.upsert"
				/>
				<div v-else class="flex min-h-0 flex-1 flex-col justify-center overflow-y-auto py-4">
					<EmptyChat :name="transport.first_name ?? ''">
						<SuggestionChips variant="rows" @pick="send" />
					</EmptyChat>
				</div>
				<p v-if="proposals.failed.value" role="alert" class="px-3 text-sm text-destructive">{{ __("Proposed changes could not be loaded. Reload the page.") }}</p>
				<div class="px-3 pb-1 pt-1">
					<PageContextChip v-if="pageContext" :context="pageContext" :hint="contextHint" @remove="dismissed = contextKey(pageContext)" />
					<SendQueue :items="queue.items.value" @remove="queue.remove" />
					<ChatComposer
						ref="composer"
						:disabled="blocked !== null"
						:disabled-reason="blocked"
						:streaming="chat.state.value.status === 'streaming' || chat.state.value.status === 'waiting'"
						v-model:provider="provider"
						:providers="bootData?.chat_providers ?? []"
						:max-chars="bootData?.max_message_chars ?? 4000"
						@send="send"
						@stop="chat.stop"
					/>
				</div>
				<DataFlowNote v-if="bootData" :provider="bootData.provider" />
			</template>
		</div>
	</div>
</template>
