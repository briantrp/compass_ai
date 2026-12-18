<script setup lang="ts">
import { computed } from "vue"
import { Button } from "@/chat/ui/button"
import { Card, CardContent } from "@/chat/ui/card"
import KaiAvatar from "@/components/kai/KaiAvatar.vue"
import type { GateReason } from "@/components/shell/gate"
import { __ } from "@/i18n/translate"

// Settings is another entry (Tailwind 3 and Frappe UI): the links are normal page loads.
const SETTINGS_GENERAL = "/compass/settings/general"
const SETTINGS_PROVIDERS = "/compass/settings/providers"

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
	if (props.reason === "off_disabled") return SETTINGS_GENERAL
	if (props.reason === "off_no_provider" || props.reason === "off_untested") return SETTINGS_PROVIDERS
	return null
})
</script>

<template>
	<div class="flex h-full items-center justify-center p-6">
		<Card class="w-full max-w-md" aria-labelledby="gate-title">
			<CardContent class="flex flex-col items-center gap-3 p-6 text-center">
				<KaiAvatar state="idle" size="lg" :class="reason.startsWith('off_') ? 'opacity-50 grayscale' : ''" />
				<h1 id="gate-title" class="text-xl font-semibold">{{ copy.title }}</h1>
				<p class="text-sm text-muted-foreground">{{ copy.text }}</p>
				<Button v-if="reason === 'boot_failed'" class="mt-2" @click="emit('reload')">{{ __("Reload") }}</Button>
				<template v-else-if="settingsTarget">
					<Button v-if="isAdmin" as-child class="mt-2">
						<a :href="settingsTarget">{{ __("Open settings") }}</a>
					</Button>
					<p v-else class="mt-2 text-sm font-medium">{{ __("Ask a Compass admin to switch it on.") }}</p>
				</template>
			</CardContent>
		</Card>
	</div>
</template>
