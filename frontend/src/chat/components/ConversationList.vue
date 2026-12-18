<script setup lang="ts">
import { Plus, Trash2 } from "lucide-vue-next"
import { ref } from "vue"
import {
	AlertDialog,
	AlertDialogAction,
	AlertDialogCancel,
	AlertDialogContent,
	AlertDialogDescription,
	AlertDialogFooter,
	AlertDialogHeader,
	AlertDialogTitle,
} from "@/chat/ui/alert-dialog"
import { Button } from "@/chat/ui/button"
import { Skeleton } from "@/chat/ui/skeleton"
import { __ } from "@/i18n/translate"
import type { ConversationItem } from "@/types/chat"
import type { LoadState } from "@/types/state"

defineProps<{ items: ConversationItem[]; activeId: string | null; state: LoadState; hasMore: boolean }>()
const emit = defineEmits<{ select: [id: string | null]; remove: [id: string]; loadMore: []; retry: [] }>()

// `open` and the target are separate: the dialog closes itself before the click handler runs
const open = ref(false)
const target = ref<string | null>(null)

function ask(id: string): void {
	target.value = id
	open.value = true
}

function confirmRemove(): void {
	if (target.value) emit("remove", target.value)
	target.value = null
}
</script>

<template>
	<nav class="flex h-full flex-col gap-2 p-3" :aria-label="__('Conversations')">
		<Button variant="outline" @click="emit('select', null)">
			<Plus class="h-4 w-4" aria-hidden="true" />
			{{ __("New conversation") }}
		</Button>
		<div v-if="state.status === 'loading' || state.status === 'idle'" class="space-y-2" aria-busy="true">
			<Skeleton v-for="i in 6" :key="i" class="h-9 w-full" data-testid="skeleton-row" />
		</div>
		<div v-else-if="state.status === 'error'" class="space-y-2 text-sm" role="alert">
			<p>{{ __("The conversations could not be loaded.") }}</p>
			<Button size="sm" variant="outline" @click="emit('retry')">{{ __("Try again") }}</Button>
		</div>
		<p v-else-if="items.length === 0" class="text-sm text-muted-foreground">{{ __("No conversations yet.") }}</p>
		<ul v-else class="min-h-0 flex-1 space-y-1 overflow-y-auto">
			<li v-for="item in items" :key="item.name" class="group flex items-center gap-1">
				<button
					type="button"
					class="min-w-0 flex-1 truncate rounded-lg px-3 py-2 text-left text-sm hover:bg-accent"
					:class="{ 'bg-accent font-medium': item.name === activeId }"
					:aria-current="item.name === activeId ? 'page' : undefined"
					@click="emit('select', item.name)"
				>
					{{ item.title }}
				</button>
				<button
					type="button"
					class="rounded-lg p-2 hover:bg-accent"
					:aria-label="__('Delete conversation')"
					@click="ask(item.name)"
				>
					<Trash2 class="h-4 w-4" aria-hidden="true" />
				</button>
			</li>
			<li v-if="hasMore">
				<Button variant="ghost" size="sm" class="w-full" @click="emit('loadMore')">{{ __("Load more") }}</Button>
			</li>
		</ul>
		<AlertDialog v-model:open="open">
			<AlertDialogContent>
				<AlertDialogHeader>
					<AlertDialogTitle>{{ __("Delete this conversation?") }}</AlertDialogTitle>
					<AlertDialogDescription>{{ __("This cannot be undone.") }}</AlertDialogDescription>
				</AlertDialogHeader>
				<AlertDialogFooter>
					<AlertDialogCancel>{{ __("Cancel") }}</AlertDialogCancel>
					<AlertDialogAction variant="destructive" @click="confirmRemove">{{ __("Delete") }}</AlertDialogAction>
				</AlertDialogFooter>
			</AlertDialogContent>
		</AlertDialog>
	</nav>
</template>
