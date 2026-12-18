<script setup lang="ts">
import type { ClassValue } from "clsx"
import { computed, useAttrs } from "vue"
import { cn } from "@/lib/utils"
import { buttonVariants, type ButtonVariants } from "."

defineOptions({ inheritAttrs: false })
const props = withDefaults(
	defineProps<{ variant?: ButtonVariants["variant"]; size?: ButtonVariants["size"]; type?: "button" | "submit" }>(),
	{ variant: "default", size: "default", type: "button" },
)
const attrs = useAttrs()
// a caller class wins over a variant class (twMerge), so `rounded-full` can replace `rounded-lg`
const classes = computed(() => cn(buttonVariants({ variant: props.variant, size: props.size }), attrs.class as ClassValue))
const rest = computed(() => Object.fromEntries(Object.entries(attrs).filter(([key]) => key !== "class")))
</script>

<template>
	<button v-bind="rest" :type="props.type" :class="classes">
		<slot />
	</button>
</template>
