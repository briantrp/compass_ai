<script setup lang="ts">
import { computed } from "vue"
import { RouterLink } from "vue-router"
import { __ } from "@/i18n/translate"
import KaiAvatar from "@/components/kai/KaiAvatar.vue"
import { Button } from "@/components/ui/button"
import type { GateReason } from "./gate"

const props = defineProps<{ reason: GateReason; isAdmin: boolean }>()
const emit = defineEmits<{ reload: [] }>()

interface Copy {
	title: string
	text: string
}

const copy = computed<Copy>(() => {
	switch (props.reason) {
		case "boot_failed":
			return {
				title: __("Compass could not start"),
				text: __("Reload the page. If this keeps happening, ask a Compass admin."),
			}
		case "no_role":
			return {
				title: __("Compass is not available for your account"),
				text: __("You need the role Compass User. Ask a Compass admin to assign it."),
			}
		case "no_admin_role":
			return {
				title: __("Settings are not available for your account"),
				text: __("You need the role Compass Admin to open the settings."),
			}
		case "no_skill_role":
			return {
				title: __("Skills are not available for your account"),
				text: __("You need the role Compass Agent Builder or Compass Admin to edit skills."),
			}
		case "no_agent_role":
			return {
				title: __("Agents are not available for your account"),
				text: __("You need the role Compass Agent Builder to use agents."),
			}
		case "no_agent_user_role":
			return {
				title: __("Agents are not available for your account"),
				text: __("You need the role Compass User. Ask a Compass admin to assign it."),
			}
		case "off_disabled":
			return { title: __("Kai is switched off"), text: __("Compass is switched off on this site.") }
		case "off_no_provider":
			return { title: __("Kai is switched off"), text: __("No chat provider is set up.") }
		default:
			return {
				title: __("Kai is switched off"),
				text: __("The chat provider has not passed the connection test yet."),
			}
	}
})

const settingsTarget = computed<string | null>(() => {
	if (props.reason === "off_disabled") return "/settings/general"
	if (props.reason === "off_no_provider" || props.reason === "off_untested") return "/settings/providers"
	return null
})
</script>

<template>
	<div class="flex h-full items-center justify-center p-6">
		<section
			class="flex w-full max-w-md flex-col items-center gap-3 rounded-2xl border cp-line bg-cp-bg p-8 text-center shadow-cp"
			aria-labelledby="gate-title"
		>
			<KaiAvatar state="idle" size="lg" :class="reason.startsWith('off_') ? 'opacity-50 grayscale' : ''" />
			<h1 id="gate-title" class="text-xl font-semibold">{{ copy.title }}</h1>
			<p class="text-sm cp-muted">{{ copy.text }}</p>
			<Button v-if="reason === 'boot_failed'" class="mt-2" @click="emit('reload')">
				{{ __("Reload") }}
			</Button>
			<template v-else-if="settingsTarget">
				<RouterLink
					v-if="isAdmin"
					:to="settingsTarget"
					class="mt-2 inline-flex h-9 items-center rounded-lg bg-cp-accent px-4 text-sm font-medium text-cp-on-accent hover:opacity-90"
				>
					{{ __("Open settings") }}
				</RouterLink>
				<p v-else class="mt-2 text-sm font-medium">{{ __("Ask a Compass admin to switch it on.") }}</p>
			</template>
		</section>
	</div>
</template>
