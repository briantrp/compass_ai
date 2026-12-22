<script setup lang="ts">
import { BotIcon, ClipboardCheckIcon, MoonIcon, SearchIcon, SettingsIcon, SquarePenIcon, SunIcon } from "lucide-vue-next"
import { computed, nextTick, onMounted, ref, watch } from "vue"
import { RouterLink, useRoute, useRouter } from "vue-router"
import {
	Sidebar,
	SidebarContent,
	SidebarFooter,
	SidebarHeader,
	SidebarInput,
	SidebarMenu,
	SidebarMenuButton,
	SidebarMenuItem,
	SidebarTrigger,
	useSidebar,
} from "@/chat/ui/sidebar"
import CompassLogo from "@/components/brand/CompassLogo.vue"
import { useTheme } from "@/composables/useTheme"
import { __ } from "@/i18n/translate"
import { useChatStore } from "@/stores/chat"
import type { BootData } from "@/types/boot"
import ChatList from "./ChatList.vue"

const props = defineProps<{ access: BootData["access"] }>()

// Settings is another entry (Tailwind 3 and Frappe UI): the link is a normal page load.
const SETTINGS_URL = "/compass/settings/general"
const SKILLS_URL = "/compass/settings/skills"
const AGENTS_URL = "/compass/agents"

const route = useRoute()
const router = useRouter()
const store = useChatStore()
const { isMobile, setOpenMobile } = useSidebar()
const { theme, toggle: toggleTheme } = useTheme()

const searching = ref(false)
const query = ref("")
const searchInput = ref<{ $el: HTMLInputElement } | null>(null)

const settingsUrl = computed(() => (props.access.admin ? SETTINGS_URL : props.access.builder ? SKILLS_URL : null))
const themeLabel = computed(() => (theme.value === "dark" ? __("Switch to light theme") : __("Switch to dark theme")))

async function toggleSearch(): Promise<void> {
	searching.value = !searching.value
	if (!searching.value) {
		query.value = ""
		return
	}
	await nextTick()
	searchInput.value?.$el.focus()
}

function closeSearch(): void {
	searching.value = false
	query.value = ""
}

onMounted(() => {
	if (props.access.user && store.listState.status === "idle") void store.loadFirstPage()
})

// a phone shows the bar as a sheet: choosing a page puts it away
watch(
	() => route.fullPath,
	() => {
		if (isMobile.value) setOpenMobile(false)
	},
)

function onSelect(id: string): void {
	void router.push(`/chat/${id}`)
}

async function onRemove(id: string): Promise<void> {
	const wasActive = store.activeId === id
	await store.remove(id)
	// store.remove already picked the next chat; the route has to follow
	if (wasActive) void router.replace(store.activeId ? `/chat/${store.activeId}` : "/chat")
}
</script>

<template>
	<Sidebar variant="inset">
		<SidebarHeader>
			<div class="flex items-center justify-between">
				<RouterLink to="/chat" class="rounded-lg px-1 py-1" :aria-label="__('Compass')">
					<CompassLogo />
				</RouterLink>
				<SidebarTrigger />
			</div>
			<SidebarMenu v-if="access.user">
				<SidebarMenuItem>
					<SidebarMenuButton as-child>
						<RouterLink to="/chat">
							<SquarePenIcon aria-hidden="true" />
							<span>{{ __("New chat") }}</span>
						</RouterLink>
					</SidebarMenuButton>
				</SidebarMenuItem>
				<SidebarMenuItem>
					<SidebarMenuButton as-child>
						<RouterLink to="/approvals">
							<ClipboardCheckIcon aria-hidden="true" />
							<span>{{ __("Pending approvals") }}</span>
						</RouterLink>
					</SidebarMenuButton>
				</SidebarMenuItem>
				<SidebarMenuItem v-if="access.builder">
					<SidebarMenuButton as-child>
						<a :href="AGENTS_URL">
							<BotIcon aria-hidden="true" />
							<span>{{ __("Agents") }}</span>
						</a>
					</SidebarMenuButton>
				</SidebarMenuItem>
				<SidebarMenuItem>
					<SidebarMenuButton :aria-expanded="searching" @click="toggleSearch">
						<SearchIcon aria-hidden="true" />
						<span>{{ __("Search") }}</span>
					</SidebarMenuButton>
				</SidebarMenuItem>
			</SidebarMenu>
			<SidebarInput
				v-if="searching"
				ref="searchInput"
				v-model="query"
				type="search"
				:aria-label="__('Search chats')"
				:placeholder="__('Search chats')"
				@keydown.esc="closeSearch"
			/>
		</SidebarHeader>
		<SidebarContent>
			<ChatList
				v-if="access.user"
				:items="store.conversations"
				:active-id="store.activeId"
				:state="store.listState"
				:has-more="store.hasMore"
				:query="query"
				@select="onSelect"
				@remove="onRemove"
				@load-more="store.loadMore"
				@retry="store.loadFirstPage"
			/>
		</SidebarContent>
		<SidebarFooter>
			<SidebarMenu>
				<SidebarMenuItem v-if="settingsUrl">
					<SidebarMenuButton as-child>
						<a :href="settingsUrl">
							<SettingsIcon aria-hidden="true" />
							<span>{{ __("Settings") }}</span>
						</a>
					</SidebarMenuButton>
				</SidebarMenuItem>
				<SidebarMenuItem>
					<SidebarMenuButton :aria-label="themeLabel" @click="toggleTheme">
						<component :is="theme === 'dark' ? SunIcon : MoonIcon" aria-hidden="true" />
						<span>{{ theme === "dark" ? __("Light theme") : __("Dark theme") }}</span>
					</SidebarMenuButton>
				</SidebarMenuItem>
			</SidebarMenu>
		</SidebarFooter>
	</Sidebar>
</template>
