<script setup lang="ts">
import { computed } from "vue"
import { Context, ContextContent, ContextContentBody, ContextContentHeader, ContextTrigger } from "@/components/ai-elements/context"
import { __ } from "@/i18n/translate"
import { transportLang } from "@/api/transport"
import type { BootData } from "@/types/boot"

// The daily token limit of the user as AI Elements "Context": percent in the trigger, bar and reset time on hover.
const props = defineProps<{ limit: NonNullable<BootData["limit"]> }>()

const resets = computed(() => new Date(props.limit.resets_at).toLocaleString(transportLang()))
</script>

<template>
	<Context :used-tokens="limit.used" :max-tokens="limit.max">
		<ContextTrigger size="sm" class="text-xs" />
		<ContextContent align="end">
			<ContextContentHeader />
			<ContextContentBody class="text-xs text-muted-foreground">
				{{ __("Daily AI limit. It resets at {0}.", [resets]) }}
			</ContextContentBody>
		</ContextContent>
	</Context>
</template>
