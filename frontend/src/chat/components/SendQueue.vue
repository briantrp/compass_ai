<script setup lang="ts">
import { XIcon } from "lucide-vue-next"
import {
	Queue,
	QueueItem,
	QueueItemAction,
	QueueItemActions,
	QueueItemContent,
	QueueItemIndicator,
	QueueList,
	QueueSection,
	QueueSectionContent,
	QueueSectionLabel,
	QueueSectionTrigger,
} from "@/components/ai-elements/queue"
import { __ } from "@/i18n/translate"
import type { QueuedMessage } from "@/composables/useSendQueue"

// Questions typed while Kai answers: visible above the input, removable one by one, sent in order afterwards.
defineProps<{ items: QueuedMessage[] }>()
const emit = defineEmits<{ remove: [id: number] }>()
</script>

<template>
	<Queue v-if="items.length" class="mb-2" data-testid="send-queue">
		<QueueSection>
			<QueueSectionTrigger>
				<QueueSectionLabel :count="items.length" :label="__('queued')" />
			</QueueSectionTrigger>
			<QueueSectionContent>
				<QueueList>
					<QueueItem v-for="item in items" :key="item.id">
						<div class="flex items-center gap-2">
							<QueueItemIndicator />
							<QueueItemContent>{{ item.text }}</QueueItemContent>
							<QueueItemActions>
								<QueueItemAction
									class="focus-visible:opacity-100"
									:aria-label="__('Remove from queue')"
									@click="emit('remove', item.id)"
								>
									<XIcon class="size-3" aria-hidden="true" />
								</QueueItemAction>
							</QueueItemActions>
						</div>
					</QueueItem>
				</QueueList>
			</QueueSectionContent>
		</QueueSection>
	</Queue>
</template>
