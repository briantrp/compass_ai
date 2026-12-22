<script setup lang="ts">
import { computed } from "vue"
import type { StreamState } from "@/api/stream"
import { Skeleton } from "@/chat/ui/skeleton"
import Conversation from "@/components/ai-elements/conversation/Conversation.vue"
import ConversationScrollButton from "@/components/ai-elements/conversation/ConversationScrollButton.vue"
import type { ActionItem } from "@/types/actions"
import type { MessageItem } from "@/types/chat"
import type { LoadState } from "@/types/state"
import { transportLang } from "@/api/transport"
import ActionCard from "./ActionCard.vue"
import ChatMessage from "./ChatMessage.vue"
import DayCheckpoint from "./DayCheckpoint.vue"

const props = defineProps<{ messages: MessageItem[]; stream: StreamState; state: LoadState; actions?: ActionItem[] }>()
const emit = defineEmits<{ retry: []; source: [n: number]; action: [action: ActionItem] }>()

// a card sits under the answer that proposed it; one whose message is not loaded goes to the end
const actionsOf = (message: string) => (props.actions ?? []).filter((a) => a.message === message)
const unplaced = computed(() => {
	const names = new Set(props.messages.map((m) => m.name))
	return (props.actions ?? []).filter((a) => !names.has(a.message))
})

// the stream belongs to the last message while an answer runs
const liveName = computed(() => {
	const last = props.messages[props.messages.length - 1]
	const running = props.stream.status === "waiting" || props.stream.status === "streaming"
	return last && last.role === "assistant" && running ? last.name : null
})
// Frappe stores "YYYY-MM-DD HH:MM:SS": the first ten characters are the day
const day = (message: MessageItem) => message.creation.slice(0, 10)
const manyDays = computed(() => new Set(props.messages.map(day)).size > 1)
function dayLabel(message: MessageItem): string {
	const date = new Date(`${day(message)}T00:00:00`)
	return Number.isNaN(date.getTime()) ? day(message) : date.toLocaleDateString(transportLang(), { weekday: "long", day: "numeric", month: "long" })
}
function startsDay(index: number): boolean {
	const message = props.messages[index]
	return !!message && manyDays.value && (index === 0 || day(props.messages[index - 1]!) !== day(message))
}
const signal = computed(() => [props.messages.length, props.stream, props.actions?.length])
</script>

<template>
	<Conversation :signal="signal">
		<div v-if="state.status === 'loading'" class="space-y-4 px-4" aria-busy="true">
			<Skeleton v-for="i in 3" :key="i" class="h-16 w-full" />
		</div>
		<template v-else>
			<template v-for="(message, index) in messages" :key="message.name">
				<DayCheckpoint v-if="startsDay(index)" :label="dayLabel(message)" />
				<ChatMessage
					:message="message"
					:stream="message.name === liveName ? stream : null"
					@retry="emit('retry')"
					@source="emit('source', $event)"
				/>
				<div v-if="actionsOf(message.name).length" class="px-4">
					<ActionCard v-for="action in actionsOf(message.name)" :key="action.name" :action="action" @updated="emit('action', $event)" />
				</div>
			</template>
			<div v-if="unplaced.length" class="px-4">
				<ActionCard v-for="action in unplaced" :key="action.name" :action="action" @updated="emit('action', $event)" />
			</div>
		</template>
		<template #overlay><ConversationScrollButton /></template>
	</Conversation>
</template>
