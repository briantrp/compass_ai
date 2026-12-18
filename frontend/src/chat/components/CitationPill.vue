<script setup lang="ts">
import { InlineCitation, InlineCitationCard, InlineCitationCardBody, InlineCitationSource } from "@/components/ai-elements/inline-citation"
import { Badge } from "@/chat/ui/badge"
import { HoverCardTrigger } from "@/chat/ui/hover-card"
import { docUrl } from "@/utils/links"
import { __ } from "@/i18n/translate"
import type { SourceItem } from "@/types/chat"

// [n] in the answer text: a pill that opens a hover card with the source (title, DocType, link).
defineProps<{ n: number; source: Extract<SourceItem, { accessible: true }> }>()
const emit = defineEmits<{ pick: [n: number] }>()
</script>

<template>
	<InlineCitation class="inline">
		<InlineCitationCard>
			<HoverCardTrigger as-child>
				<Badge
					as="button"
					type="button"
					variant="secondary"
					class="mx-0.5 h-5 min-w-5 cursor-pointer rounded-full px-1.5 text-[11px]"
					:aria-label="__('Source {0}', [n])"
					@click="emit('pick', n)"
				>
					{{ n }}
				</Badge>
			</HoverCardTrigger>
			<InlineCitationCardBody class="p-3">
				<InlineCitationSource :title="source.label" :description="source.doctype">
					<a :href="docUrl(source.doctype, source.docname)" target="_blank" rel="noopener noreferrer" class="text-xs underline">
						{{ source.docname }}
					</a>
				</InlineCitationSource>
			</InlineCitationCardBody>
		</InlineCitationCard>
	</InlineCitation>
</template>
