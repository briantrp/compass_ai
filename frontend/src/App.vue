<script setup lang="ts">
import { computed, ref } from "vue"
import { RouterView, useRoute } from "vue-router"
import AppShell from "@/components/shell/AppShell.vue"
import GateState from "@/components/shell/GateState.vue"
import { gateFor } from "@/components/shell/gate"
import { provideBoot, type BootState } from "@/composables/useBoot"
import { provideUserName } from "@/composables/useUserName"
import type { BootResult } from "@/boot"

const props = defineProps<{ boot: BootResult }>()

const state = ref<BootState>(
	props.boot.status === "ready" ? { status: "ready", boot: props.boot.boot } : { status: "failed" },
)
provideBoot(state)
provideUserName(props.boot.transport?.first_name ?? "")

const route = useRoute()
const access = computed(() =>
	state.value.status === "ready"
		? state.value.boot.access
		: { user: false, admin: false, builder: false },
)
const isAdmin = computed(() => access.value.admin)
const reason = computed(() => gateFor(route.meta.kind ?? "chat", state.value))

function reload(): void {
	location.reload()
}
</script>

<template>
	<AppShell :access="access">
		<GateState v-if="reason" :reason="reason" :is-admin="isAdmin" @reload="reload" />
		<Suspense v-else>
			<RouterView />
			<template #fallback><div class="p-8" aria-busy="true"></div></template>
		</Suspense>
	</AppShell>
</template>
