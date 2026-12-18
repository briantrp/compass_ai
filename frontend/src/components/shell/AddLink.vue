<script setup lang="ts">
import { Plus } from "lucide-vue-next"
import { RouterLink } from "vue-router"

// "Add ..." on the settings lists: a link to the form, drawn as the primary button.
defineProps<{ to: string }>()
</script>

<template>
	<RouterLink
		:to="to"
		class="inline-flex h-8 items-center gap-1.5 rounded-lg bg-cp-accent px-3 text-sm font-medium text-cp-on-accent hover:bg-cp-accent-hover focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cp-sky"
	>
		<Plus class="h-4 w-4" aria-hidden="true" />
		<slot />
	</RouterLink>
</template>
