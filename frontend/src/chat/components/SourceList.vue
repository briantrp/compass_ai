<script setup lang="ts">
import { FileTextIcon } from "lucide-vue-next"
import { InlineCitationSource } from "@/components/ai-elements/inline-citation"
import Sources from "@/components/ai-elements/sources/Sources.vue"
import SourcesContent from "@/components/ai-elements/sources/SourcesContent.vue"
import SourcesTrigger from "@/components/ai-elements/sources/SourcesTrigger.vue"
import { __ } from "@/i18n/translate"
import type { SourceItem } from "@/types/chat"
import { docUrl } from "@/utils/links"

defineProps<{ sources: SourceItem[] }>()
</script>

<template>
	<Sources v-if="sources.length">
		<SourcesTrigger :count="sources.length" />
		<SourcesContent>
			<ol class="flex flex-col gap-1.5" :aria-label="__('Sources')">
				<li v-for="source in sources" :id="`source-${source.n}`" :key="source.n">
					<!-- PERM-06: an unreadable source shows neither name nor title nor link -->
					<a
						v-if="source.accessible"
						:href="docUrl(source.doctype, source.docname)"
						:aria-label="`[${source.n}] ${source.label}, ${source.doctype}`"
						class="flex items-center gap-2 rounded-xl border border-transparent bg-muted px-2.5 py-1.5 text-foreground hover:border-primary hover:bg-secondary"
						target="_blank"
						rel="noopener noreferrer"
					>
						<FileTextIcon class="size-4 shrink-0 text-success" aria-hidden="true" />
						<InlineCitationSource class="min-w-0 space-y-0 leading-tight" :title="`[${source.n}] ${source.label}`" :description="source.doctype" />
					</a>
					<span v-else class="flex items-center gap-2 rounded-xl bg-muted px-2.5 py-1.5 text-muted-foreground">
						<FileTextIcon class="size-4 shrink-0" aria-hidden="true" />
						[{{ source.n }}] {{ __("Source no longer available") }}
					</span>
				</li>
			</ol>
		</SourcesContent>
	</Sources>
</template>
