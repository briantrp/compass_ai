<script setup lang="ts">
import {
	Activity,
	Blocks,
	BookOpen,
	Bot,
	ClipboardCheck,
	Cpu,
	FileText,
	MessageSquare,
	Moon,
	PanelLeftClose,
	Settings,
	ShieldBan,
	ScrollText,
	ShieldOff,
	SlidersHorizontal,
	Sun,
	Wrench,
	type LucideIcon,
} from "lucide-vue-next"
import { computed } from "vue"
import { RouterLink, useRoute } from "vue-router"
import CompassLogo from "@/components/brand/CompassLogo.vue"
import { useSidebar } from "@/composables/useSidebar"
import { useTheme } from "@/composables/useTheme"
import { __ } from "@/i18n/translate"
import type { BootData } from "@/types/boot"

// The chat page is another entry (Tailwind 4), so the way back to it is a normal page load.
const CHAT_URL = "/compass/chat"

const props = defineProps<{ access: BootData["access"] }>()

const { toggle: toggleSidebar } = useSidebar()
const { theme, toggle: toggleTheme } = useTheme()

interface NavItem {
	to: string
	label: string
	icon?: LucideIcon
}

const settingsItems = computed<NavItem[]>(() => {
	const list: NavItem[] = []
	if (props.access.admin) {
		list.push(
			{ to: "/settings/general", label: __("General"), icon: SlidersHorizontal },
			{ to: "/settings/providers", label: __("Providers"), icon: Cpu },
			{ to: "/settings/apps", label: __("Apps and knowledge"), icon: Blocks },
			{ to: "/settings/field-blocks", label: __("Blocked fields"), icon: ShieldOff },
			{ to: "/settings/restrictions", label: __("Restrictions"), icon: ShieldBan },
			{ to: "/settings/summary", label: __("Summaries"), icon: FileText },
			{ to: "/settings/tools", label: __("Tools and skills"), icon: Wrench },
			{ to: "/settings/ops", label: __("Operations"), icon: Activity },
			{ to: "/settings/audit", label: __("Audit log"), icon: ScrollText },
		)
	}
	if (props.access.admin || props.access.builder) list.push({ to: "/settings/skills", label: __("Skills"), icon: BookOpen })
	return list
})

// agents are a main page of their own: the settings list stays away there, one link leads to it
const route = useRoute()
const onAgents = computed(() => route.path === "/agents" || route.path.startsWith("/agents/"))
const settingsHome = computed(() => settingsItems.value[0]?.to)

const themeLabel = computed(() =>
	theme.value === "dark" ? __("Switch to light theme") : __("Switch to dark theme"),
)
const rowClass =
	"flex h-8 w-full items-center gap-2 rounded-lg px-2 text-[13px] text-cp-text hover:bg-cp-hover"
</script>

<template>
	<nav :aria-label="__('Compass')" class="flex h-full w-64 flex-col gap-1 p-2">
		<div class="flex items-center justify-between px-1 pb-1 pt-1">
			<a :href="CHAT_URL" class="rounded-lg px-1 py-1" :aria-label="__('Compass')">
				<CompassLogo />
			</a>
			<button
				type="button"
				class="rounded-lg p-1.5 text-cp-subtle hover:bg-cp-hover"
				:aria-label="__('Close sidebar')"
				aria-expanded="true"
				aria-controls="app-sidebar"
				@click="toggleSidebar"
			>
				<PanelLeftClose class="h-4 w-4" aria-hidden="true" />
			</button>
		</div>
		<a v-if="access.user" :href="CHAT_URL" :class="rowClass">
			<MessageSquare class="h-4 w-4" aria-hidden="true" />
			{{ __("Chat") }}
		</a>
		<!-- the approvals page belongs to the chat entry: a normal page load -->
		<a v-if="access.user" href="/compass/approvals" :class="rowClass">
			<ClipboardCheck class="h-4 w-4" aria-hidden="true" />
			{{ __("Pending approvals") }}
		</a>
		<RouterLink v-if="access.builder && access.user" to="/agents" :class="rowClass" active-class="bg-cp-hover font-medium text-cp-text-strong">
			<Bot class="h-4 w-4" aria-hidden="true" />
			{{ __("Agents") }}
		</RouterLink>
		<div v-if="onAgents" class="flex-1"></div>
		<p v-if="!onAgents && settingsItems.length" class="mt-2 px-2 pb-1 font-body text-[11px] font-medium uppercase tracking-wide text-cp-subtle">{{ __("Settings") }}</p>
		<ul v-if="!onAgents" class="min-h-0 flex-1 space-y-px overflow-y-auto">
			<li v-for="item in settingsItems" :key="item.to">
				<RouterLink :to="item.to" :class="rowClass" active-class="bg-cp-hover font-medium text-cp-text-strong">
					<component :is="item.icon" v-if="item.icon" class="h-4 w-4" aria-hidden="true" />
					{{ item.label }}
				</RouterLink>
			</li>
		</ul>
		<div class="border-t cp-line pt-1">
			<RouterLink v-if="onAgents && settingsHome" :to="settingsHome" :class="rowClass">
				<Settings class="h-4 w-4" aria-hidden="true" />
				{{ __("Settings") }}
			</RouterLink>
			<button type="button" :class="rowClass" :aria-label="themeLabel" @click="toggleTheme">
				<component :is="theme === 'dark' ? Sun : Moon" class="h-4 w-4" aria-hidden="true" />
				{{ theme === "dark" ? __("Light theme") : __("Dark theme") }}
			</button>
		</div>
	</nav>
</template>
