<!--
  Adapted from AI Elements Vue (https://github.com/vuepont/ai-elements-vue), Apache License 2.0,
  Copyright 2025 cwandev. Changed by Compass: see THIRD-PARTY-NOTICES.md.
-->
<script setup lang="ts">
import type { HTMLAttributes } from "vue"
import { cn } from "@/lib/utils"

const props = defineProps<{ class?: HTMLAttributes["class"] }>()
</script>

<template>
	<div
		:class="
			cn(
				'flex min-w-0 flex-col gap-2 text-sm',
				'group-[.is-user]:ml-auto group-[.is-user]:max-w-[85%] group-[.is-user]:rounded-3xl group-[.is-user]:rounded-br-md group-[.is-user]:bg-secondary group-[.is-user]:px-4 group-[.is-user]:py-2.5',
				'group-[.is-assistant]:flex-1',
				props.class,
			)
		"
	>
		<slot />
	</div>
</template>
