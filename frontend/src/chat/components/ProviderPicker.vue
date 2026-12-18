<script setup lang="ts">
import { computed, ref } from "vue"
import { CheckIcon, ChevronDownIcon } from "lucide-vue-next"
import { Button } from "@/chat/ui/button"
import {
	ModelSelector,
	ModelSelectorContent,
	ModelSelectorEmpty,
	ModelSelectorGroup,
	ModelSelectorInput,
	ModelSelectorItem,
	ModelSelectorList,
	ModelSelectorName,
	ModelSelectorTrigger,
} from "@/components/ai-elements/model-selector"
import { __ } from "@/i18n/translate"
import type { BootData } from "@/types/boot"

// Which chat provider answers. One provider is a plain label; several open the model selector.
// No logo: the AI Elements logo component loads images from a foreign host.
const props = defineProps<{ providers: BootData["chat_providers"] }>()
const selected = defineModel<string | null>({ default: null })
const open = ref(false)

const current = computed(() => props.providers.find((p) => p.name === selected.value) ?? props.providers[0] ?? null)

function pick(name: unknown): void {
	if (typeof name !== "string") return
	selected.value = name
	open.value = false
}
</script>

<template>
	<div v-if="current" data-testid="provider-picker" class="min-w-0">
		<span v-if="providers.length === 1" class="px-2 text-xs text-muted-foreground" :title="current.model">{{ current.label }}</span>
		<ModelSelector v-else v-model:open="open">
			<ModelSelectorTrigger as-child>
				<Button variant="ghost" size="sm" class="h-7 max-w-56 gap-1 rounded-full px-2 text-xs font-normal text-muted-foreground" type="button">
					<span class="truncate">{{ current.label }}</span>
					<ChevronDownIcon class="size-3.5 shrink-0" aria-hidden="true" />
				</Button>
			</ModelSelectorTrigger>
			<ModelSelectorContent :title="__('Choose a model')" @update:model-value="pick">
				<ModelSelectorInput :placeholder="__('Search models')" />
				<ModelSelectorList>
					<ModelSelectorEmpty>{{ __("No model found.") }}</ModelSelectorEmpty>
					<ModelSelectorGroup :heading="__('Models')">
						<ModelSelectorItem v-for="p in providers" :key="p.name" :value="p.name" @select="pick(p.name)">
							<span class="flex min-w-0 flex-1 flex-col text-left leading-tight">
								<ModelSelectorName class="flex-none text-sm">{{ p.label }}</ModelSelectorName>
								<span class="truncate text-xs text-muted-foreground">{{ p.model }}</span>
							</span>
							<CheckIcon v-if="p.name === current.name" class="size-4" aria-hidden="true" />
						</ModelSelectorItem>
					</ModelSelectorGroup>
				</ModelSelectorList>
			</ModelSelectorContent>
		</ModelSelector>
	</div>
</template>
