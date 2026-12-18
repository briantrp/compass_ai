<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { BrainIcon, ChevronDownIcon } from "lucide-vue-next"
import { CollapsibleTrigger } from "@/chat/ui/collapsible"
import { __ } from "@/i18n/translate"
import Shimmer from "../shimmer/Shimmer.vue"
import { useReasoningContext } from "./context"

const { isStreaming, isOpen } = useReasoningContext()
</script>

<template>
	<CollapsibleTrigger
		class="flex w-full items-center gap-2 text-sm text-muted-foreground transition-colors hover:text-foreground"
	>
		<BrainIcon class="size-4" aria-hidden="true" />
		<Shimmer v-if="isStreaming" :duration="1">{{ __("Thinking") }}</Shimmer>
		<span v-else>{{ __("Thinking") }}</span>
		<ChevronDownIcon class="size-4 transition-transform" :class="isOpen ? 'rotate-180' : 'rotate-0'" aria-hidden="true" />
	</CollapsibleTrigger>
</template>
