<script setup lang="ts">
import KaiAvatar from "@/components/kai/KaiAvatar.vue"
import { __ } from "@/i18n/translate"

defineProps<{ name: string }>()
</script>

<template>
	<div class="flex flex-col items-center gap-2 px-6 text-center">
		<KaiAvatar state="idle" size="lg" class="mb-2" />
		<h2 class="text-2xl font-semibold">
			{{ name ? __("Hello, {0}", [name]) : __("Hello") }}
		</h2>
		<p class="text-sm text-muted-foreground">{{ __("I am Kai. I answer with what you may see in your apps.") }}</p>
		<div class="mt-4 w-full"><slot /></div>
	</div>
</template>
