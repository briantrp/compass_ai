<script setup lang="ts">
import { FileTextIcon, XIcon } from "lucide-vue-next"
import { Badge } from "@/chat/ui/badge"
import { Button } from "@/chat/ui/button"
import { docTypeLabel } from "@/chat/pageContext"
import { __ } from "@/i18n/translate"
import type { PageContext } from "@/types/chat"

// The page the user looks at, like the context chip of other assistants. Only doctype and name are shown:
// the document itself is read by the server, with the permissions of the user, when the question is sent.
withDefaults(defineProps<{ context: PageContext; hint: string | null; removable?: boolean }>(), { removable: true })
const emit = defineEmits<{ remove: [] }>()
</script>

<template>
	<div class="flex flex-col gap-1 px-1 pb-2">
		<div class="flex items-center">
			<Badge variant="secondary" class="h-7 max-w-full gap-1.5 rounded-full pl-2.5 pr-1 text-xs" data-testid="page-context">
				<FileTextIcon aria-hidden="true" />
				<span class="truncate">{{ docTypeLabel(context.doctype) }} {{ context.name }}</span>
				<Button
					v-if="removable"
					variant="ghost"
					size="icon"
					class="size-5 rounded-full"
					:aria-label="__('Remove context')"
					@click="emit('remove')"
				>
					<XIcon class="size-3" aria-hidden="true" />
				</Button>
			</Badge>
		</div>
		<p v-if="hint" class="px-1 text-xs text-muted-foreground" role="status">{{ hint }}</p>
	</div>
</template>
