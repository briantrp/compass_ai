<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { ChevronDownIcon } from "lucide-vue-next"
import { CollapsibleTrigger } from "@/chat/ui/collapsible"
import { Badge } from "@/chat/ui/badge"
import { __ } from "@/i18n/translate"

// Changed: fixed label "Sources" with a count badge (translatable), open by default.
defineProps<{ count: number }>()
</script>

<template>
	<CollapsibleTrigger class="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
		{{ __("Sources") }}
		<Badge variant="secondary" class="h-4 px-1.5 text-[10px]">{{ count }}</Badge>
		<ChevronDownIcon class="size-3.5" aria-hidden="true" />
	</CollapsibleTrigger>
</template>
