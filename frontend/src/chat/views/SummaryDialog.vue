<script setup lang="ts">
import { computed } from "vue"
import { AlertCircleIcon, SparklesIcon } from "lucide-vue-next"
import { Alert, AlertDescription, AlertTitle } from "@/chat/ui/alert"
import { Button } from "@/chat/ui/button"
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/chat/ui/dialog"
import Loader from "@/components/ai-elements/loader/Loader.vue"
import Message from "@/components/ai-elements/message/Message.vue"
import MessageBody from "@/components/ai-elements/message/MessageContent.vue"
import Shimmer from "@/components/ai-elements/shimmer/Shimmer.vue"
import KaiAvatar from "@/components/kai/KaiAvatar.vue"
import { __ } from "@/i18n/translate"
import MessageContent from "@/chat/components/MessageContent.vue"
import { summaryErrorText, type SummaryView } from "@/chat/summary"

const props = defineProps<{ doctype: string; name: string; view: SummaryView }>()
const emit = defineEmits<{ nextSteps: [] }>()
const open = defineModel<boolean>("open", { required: true })

const nextSteps = computed(() => props.view.mode === "next_steps")
const title = computed(() => (nextSteps.value ? __("Next steps") : __("Summary")))
const waiting = computed(() => props.view.phase === "waiting")
const failed = computed(() => props.view.phase === "error")
const active = computed(() => props.view.phase === "waiting" || props.view.phase === "streaming")
const hasText = computed(() => props.view.phase === "done" || props.view.phase === "streaming")
// the tool steps of the next-steps job only drive the waiting state (view.steps), they are not shown
const canAskNextSteps = computed(() => !nextSteps.value && props.view.phase === "done")
</script>

<template>
	<Dialog v-model:open="open">
		<DialogContent class="flex max-h-[85vh] flex-col gap-0 overflow-hidden rounded-3xl p-0 sm:max-w-2xl">
			<DialogHeader class="flex-row items-center gap-3 border-b bg-secondary/60 px-5 py-4 pr-14">
				<KaiAvatar :state="active ? 'thinking' : 'idle'" size="sm" />
				<div class="min-w-0 text-left">
					<DialogTitle class="font-heading text-base font-semibold">{{ title }}</DialogTitle>
					<DialogDescription class="truncate text-xs">{{ doctype }} {{ name }}</DialogDescription>
				</div>
			</DialogHeader>
			<div class="min-h-0 flex-1 overflow-y-auto py-3" role="status" aria-live="polite">
				<Message from="assistant">
					<KaiAvatar :state="active ? 'thinking' : 'idle'" size="sm" class="shrink-0" />
					<MessageBody>
						<template v-if="waiting && !hasText">
							<span class="inline-flex items-center gap-2 text-muted-foreground">
								<Loader :size="14" />
								<Shimmer>{{ nextSteps ? __("Kai is looking at the context") : __("Summarising in the background") }}</Shimmer>
							</span>
							<div class="mt-2 space-y-2" aria-hidden="true">
								<div class="h-3 w-5/6 animate-pulse rounded-full bg-muted"></div>
								<div class="h-3 w-4/6 animate-pulse rounded-full bg-muted"></div>
								<div class="h-3 w-3/6 animate-pulse rounded-full bg-muted"></div>
							</div>
						</template>
						<Alert v-else-if="failed" variant="destructive">
							<AlertCircleIcon aria-hidden="true" />
							<AlertTitle>{{ nextSteps ? __("Next steps failed") : __("Summary failed") }}</AlertTitle>
							<AlertDescription>{{ summaryErrorText(view.errorKind) }}</AlertDescription>
						</Alert>
						<div v-else-if="hasText" class="leading-relaxed">
							<MessageContent :text="view.text.trim()" :sources="[]" />
							<span v-if="view.phase === 'streaming'" class="cp-cursor" aria-hidden="true"></span>
						</div>
						<div v-if="canAskNextSteps" class="pt-2">
							<Button variant="outline" size="sm" class="rounded-full" @click="emit('nextSteps')">
								<SparklesIcon aria-hidden="true" />
								{{ __("Suggest next steps") }}
							</Button>
						</div>
					</MessageBody>
				</Message>
			</div>
		</DialogContent>
	</Dialog>
</template>
