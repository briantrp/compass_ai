<script setup lang="ts">
import { computed } from "vue"
import { Input } from "@/chat/ui/input"
import { Textarea } from "@/chat/ui/textarea"
import type { ActionChange } from "@/types/actions"
import { inputKind } from "@/utils/actionValue"

// One editable value of a proposal. The draft stays text, editedPayload() turns it into the type of the field.
defineProps<{ id: string; change: ActionChange }>()
const value = defineModel<string>({ required: true })

// a number input hands over a number
const text = computed({ get: () => value.value, set: (next: string | number) => (value.value = String(next)) })
const checked = computed({ get: () => value.value === "1", set: (next: boolean) => (value.value = next ? "1" : "0") })
</script>

<template>
	<input v-if="inputKind(change) === 'checkbox'" :id="id" v-model="checked" type="checkbox" class="size-4 accent-primary" />
	<Textarea v-else-if="inputKind(change) === 'textarea'" :id="id" v-model="text" />
	<!-- "any": the default step of a time input would refuse a value with seconds -->
	<Input v-else :id="id" v-model="text" :type="inputKind(change)" :step="change.fieldtype === 'Int' || change.fieldtype === 'Long Int' ? 1 : 'any'" />
</template>
