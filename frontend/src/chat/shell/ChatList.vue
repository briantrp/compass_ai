<script setup lang="ts">
import { MoreHorizontalIcon, Trash2Icon } from "lucide-vue-next"
import { computed, ref } from "vue"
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
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/chat/ui/dropdown-menu"
import {
	SidebarGroup,
	SidebarGroupContent,
	SidebarGroupLabel,
	SidebarMenu,
	SidebarMenuAction,
	SidebarMenuButton,
	SidebarMenuItem,
	SidebarMenuSkeleton,
} from "@/chat/ui/sidebar"
import { __ } from "@/i18n/translate"
import type { ConversationItem } from "@/types/chat"
import type { LoadState } from "@/types/state"
import { groupConversations, type ConversationGroupKey } from "@/utils/groupConversations"

const props = defineProps<{
	items: ConversationItem[]
	activeId: string | null
	state: LoadState
	hasMore: boolean
	query: string
}>()
const emit = defineEmits<{ select: [id: string]; remove: [id: string]; loadMore: []; retry: [] }>()

const LABELS: Record<ConversationGroupKey, () => string> = {
	today: () => __("Today"),
	yesterday: () => __("Yesterday"),
	week: () => __("Last 7 days"),
	older: () => __("Older"),
}

const filtered = computed(() => {
	const needle = props.query.trim().toLocaleLowerCase()
	return needle ? props.items.filter((item) => item.title.toLocaleLowerCase().includes(needle)) : props.items
})
const groups = computed(() => groupConversations(filtered.value))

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
	<div class="flex min-h-0 flex-1 flex-col">
		<div v-if="state.status === 'loading' || state.status === 'idle'" class="px-1" aria-busy="true">
			<SidebarMenuSkeleton v-for="i in 5" :key="i" data-testid="skeleton-row" />
		</div>
		<div v-else-if="state.status === 'error'" class="space-y-2 px-2 text-sm" role="alert">
			<p>{{ __("The conversations could not be loaded.") }}</p>
			<Button size="sm" variant="outline" @click="emit('retry')">{{ __("Try again") }}</Button>
		</div>
		<p v-else-if="items.length === 0" class="px-2 text-[13px] text-muted-foreground">{{ __("No conversations yet. Start one.") }}</p>
		<p v-else-if="groups.length === 0" class="px-2 text-[13px] text-muted-foreground">{{ __("No matches.") }}</p>
		<template v-else>
			<SidebarGroup v-for="group in groups" :key="group.key" class="py-1">
				<SidebarGroupLabel>{{ LABELS[group.key]() }}</SidebarGroupLabel>
				<SidebarGroupContent>
					<SidebarMenu>
						<SidebarMenuItem v-for="item in group.items" :key="item.name">
							<SidebarMenuButton
								:is-active="item.name === activeId"
								:aria-current="item.name === activeId ? 'page' : undefined"
								@click="emit('select', item.name)"
							>
								<span class="truncate">{{ item.title }}</span>
							</SidebarMenuButton>
							<DropdownMenu>
								<DropdownMenuTrigger as-child>
									<SidebarMenuAction show-on-hover :aria-label="__('Conversation options')">
										<MoreHorizontalIcon aria-hidden="true" />
									</SidebarMenuAction>
								</DropdownMenuTrigger>
								<DropdownMenuContent side="right" align="start">
									<DropdownMenuItem variant="destructive" @select="ask(item.name)">
										<Trash2Icon aria-hidden="true" />
										{{ __("Delete") }}
									</DropdownMenuItem>
								</DropdownMenuContent>
							</DropdownMenu>
						</SidebarMenuItem>
					</SidebarMenu>
				</SidebarGroupContent>
			</SidebarGroup>
			<Button v-if="hasMore && !query" variant="ghost" size="sm" class="mx-2" @click="emit('loadMore')">
				{{ __("Load more") }}
			</Button>
		</template>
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
	</div>
</template>
