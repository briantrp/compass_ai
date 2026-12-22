<script setup lang="ts">
import { computed, onMounted, ref } from "vue"
import { listActions } from "@/api/actions"
import { apiErrorText } from "@/api/errors"
import ActionCard from "@/chat/components/ActionCard.vue"
import { Button } from "@/chat/ui/button"
import { Skeleton } from "@/chat/ui/skeleton"
import { __ } from "@/i18n/translate"
import type { ActionItem } from "@/types/actions"
import type { LoadState } from "@/types/state"

// Every open proposal of this user, also those of agent runs. One card per change and no bulk approval.
const items = ref<ActionItem[]>([])
const state = ref<LoadState>({ status: "loading" })
const errorText = computed(() => (state.value.status === "error" ? apiErrorText(state.value.error) : ""))

async function load(): Promise<void> {
	state.value = { status: "loading" }
	const result = await listActions({ status: "pending" })
	if (!result.ok) {
		state.value = { status: "error", error: result.error }
		return
	}
	// an overdue proposal keeps its stored status until the daily job: it is not pending any more
	items.value = result.data.filter((a) => a.status === "pending")
	state.value = { status: "ready" }
}

onMounted(load)
</script>

<template>
	<section class="flex h-full min-w-0 flex-col" aria-labelledby="approvals-title">
		<header class="flex h-12 shrink-0 items-center justify-between gap-2 pl-14 pr-4 group-has-[[data-state=expanded]]/sidebar-wrapper:pl-4">
			<h1 id="approvals-title" class="truncate font-sans text-sm font-medium">{{ __("Pending approvals") }}</h1>
			<Button variant="outline" size="sm" :disabled="state.status === 'loading'" @click="load">{{ __("Reload") }}</Button>
		</header>
		<div class="min-h-0 flex-1 overflow-y-auto">
			<div class="mx-auto w-full max-w-3xl px-4 pb-6">
				<div v-if="state.status === 'loading'" class="space-y-3" aria-busy="true">
					<Skeleton v-for="i in 3" :key="i" class="h-24 w-full" />
				</div>
				<p v-else-if="state.status === 'error'" role="alert" class="text-sm text-destructive">{{ errorText }}</p>
				<p v-else-if="items.length === 0" class="text-sm text-muted-foreground">{{ __("Nothing is waiting for your approval.") }}</p>
				<!-- a decided card stays with its result until the next reload -->
				<template v-else>
					<ActionCard v-for="action in items" :key="action.name" :action="action" />
				</template>
			</div>
		</div>
	</section>
</template>
