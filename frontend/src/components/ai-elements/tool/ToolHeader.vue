<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import { BookOpenIcon, CheckCircleIcon, ChevronDownIcon, ClockIcon, WrenchIcon, XCircleIcon } from "lucide-vue-next"
import { Badge } from "@/chat/ui/badge"
import { CollapsibleTrigger } from "@/chat/ui/collapsible"
import Loader from "../loader/Loader.vue"
import Shimmer from "../shimmer/Shimmer.vue"

// Changed: three states of Compass tool steps plus "pending" instead of the AI SDK states; no duration (AI-04).
defineProps<{
	title: string
	status: "pending" | "running" | "ok" | "error"
	skill?: boolean
	statusText: string
	/** Short argument summary shown as a badge (the DocType in most calls). */
	badge?: string
}>()
</script>

<template>
	<CollapsibleTrigger class="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm hover:bg-accent">
		<BookOpenIcon v-if="skill" class="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
		<WrenchIcon v-else class="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
		<Shimmer v-if="status === 'running'" class="font-medium">{{ title }}</Shimmer>
		<span v-else class="font-medium">{{ title }}</span>
		<Badge v-if="badge" variant="outline" class="min-w-0 max-w-56 justify-start truncate font-mono text-[11px]">{{ badge }}</Badge>
		<span class="flex-1"></span>
		<Badge
			variant="secondary"
			class="gap-1 rounded-full text-xs"
			:class="{
				'text-success': status === 'ok',
				'text-destructive': status === 'error',
			}"
		>
			<ClockIcon v-if="status === 'pending'" aria-hidden="true" />
			<Loader v-else-if="status === 'running'" :size="12" />
			<XCircleIcon v-else-if="status === 'error'" aria-hidden="true" />
			<CheckCircleIcon v-else aria-hidden="true" />
			{{ statusText }}
		</Badge>
		<ChevronDownIcon class="size-4 shrink-0 text-muted-foreground transition-transform group-data-[state=open]:rotate-180" aria-hidden="true" />
	</CollapsibleTrigger>
</template>
