<script setup lang="ts">
import { __ } from "@/i18n/translate"
import type { BootData } from "@/types/boot"

defineProps<{ provider: BootData["provider"] }>()
</script>

<template>
	<!-- one calm line: the hint about mistakes and where the question goes (AGENTS.md principle 6) -->
	<p class="mx-auto w-full max-w-3xl px-6 pb-3 pt-1 text-center text-[11px] text-muted-foreground">
		<template v-if="provider">{{ __("AI can make mistakes. Verify results. Data goes to {0}.", [provider.label]) }}</template>
		<template v-else>{{ __("AI can make mistakes. Verify results.") }}</template>
	</p>
</template>
