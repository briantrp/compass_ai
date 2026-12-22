<script setup lang="ts">
import { computed } from "vue"
import type { StreamState } from "@/api/stream"
import { errorKindText } from "@/api/errors"
import Loader from "@/components/ai-elements/loader/Loader.vue"
import Message from "@/components/ai-elements/message/Message.vue"
import MessageBody from "@/components/ai-elements/message/MessageContent.vue"
import Shimmer from "@/components/ai-elements/shimmer/Shimmer.vue"
import { Button } from "@/chat/ui/button"
import KaiAvatar from "@/components/kai/KaiAvatar.vue"
import { kaiStateFor } from "@/components/kai/kaiState"
import { __ } from "@/i18n/translate"
import { useChatStore } from "@/stores/chat"
import type { MessageItem, SourceItem, ToolCallInfo } from "@/types/chat"
import MessageContent from "./AnswerContent.vue"
import PageContextChip from "@/chat/components/PageContextChip.vue"
import ReasoningBlock from "./ReasoningBlock.vue"
import SourceList from "./SourceList.vue"
import { extractPlan } from "@/chat/plan"
import PlanCard from "./PlanCard.vue"
import DayCheckpoint from "./DayCheckpoint.vue"
import TurnSteps from "./TurnSteps.vue"

const props = defineProps<{ message: MessageItem; stream: StreamState | null }>()
const emit = defineEmits<{ retry: []; source: [n: number] }>()

const live = computed(() => {
	const s = props.stream
	return s && (s.status === "waiting" || s.status === "streaming") ? s : null
})
const streaming = computed(() => (live.value?.status === "streaming" ? live.value : null))
// models often start with blank lines
const text = computed(() => (live.value ? (streaming.value?.text ?? "") : props.message.content).trim())
// the thinking text stays after the answer, collapsed: stored by the server, the session cache only bridges the gap
const chatStore = useChatStore()
// a Markdown task list becomes a plan card, the rest of the text stays an answer
const plan = computed(() => extractPlan(text.value))
const shown = computed(() => (plan.value ? plan.value.text : text.value))
const reasoning = computed(() => streaming.value?.reasoning ?? (props.message.reasoning || chatStore.reasoning[props.message.name]) ?? "")
const sources = computed<SourceItem[]>(() => {
	const fresh = streaming.value?.sources ?? []
	return live.value ? fresh : props.message.sources
})
const tools = computed(() => {
	if (live.value) return streaming.value?.tools ?? []
	return props.message.tool_calls.map((call: ToolCallInfo, index: number) => ({
		callId: String(index),
		name: call.name,
		summary: call.summary,
		status: call.status,
	}))
})
const failed = computed(() => !live.value && props.message.status === "error")
const stopped = computed(() => !live.value && props.message.status === "stopped")
const errorText = computed(() => errorKindText(props.message.error_kind ?? "internal"))
// nothing to show yet: a shimmering line says that Kai is working
const idle = computed(() => !!live.value && !text.value && !reasoning.value && tools.value.length === 0)
</script>

<template>
	<Message v-if="message.role === 'user'" from="user">
		<MessageBody>
			<span class="whitespace-pre-wrap">{{ message.content }}</span>
			<PageContextChip v-if="message.page_context" :context="message.page_context" :hint="null" :removable="false" class="pb-0 pt-1" />
		</MessageBody>
	</Message>
	<Message v-else from="assistant">
		<KaiAvatar :state="stream ? kaiStateFor(stream) : 'idle'" size="sm" class="shrink-0" />
		<MessageBody>
			<!-- header line of the message: the avatar sits left of it, the content hangs below, indented -->
			<p class="flex h-8 items-center text-sm font-semibold text-foreground">Kai</p>
			<DayCheckpoint v-if="streaming?.notices.includes('context_cut')" :label="__('Earlier messages are summarised')" class="px-0" />
			<DayCheckpoint v-if="streaming?.notices.includes('redacted')" :label="__('Sensitive values were redacted')" class="px-0" />
			<ReasoningBlock :text="reasoning" :streaming="streaming !== null && streaming.text === ''" />
			<TurnSteps :tools="tools" :sources="sources" :running="!!live" :message="message.name" />
			<div class="leading-relaxed">
				<span v-if="idle" class="inline-flex items-center gap-2 text-muted-foreground">
					<Loader :size="14" />
					<Shimmer>{{ __("Kai is thinking") }}</Shimmer>
				</span>
				<MessageContent v-if="shown" :text="shown" :sources="sources" @source="emit('source', $event)" />
				<PlanCard v-if="plan" :items="plan.items" :streaming="!!streaming" />
				<span v-if="streaming" class="cp-cursor" aria-hidden="true"></span>
			</div>
			<SourceList :sources="sources" />
			<p v-if="stopped" class="text-sm text-muted-foreground">{{ __("Stopped") }}</p>
			<div v-if="failed" role="alert" class="flex flex-wrap items-center gap-3 text-sm">
				<span>{{ errorText }}</span>
				<Button variant="outline" size="sm" @click="emit('retry')">{{ __("Try again") }}</Button>
			</div>
		</MessageBody>
	</Message>
</template>
