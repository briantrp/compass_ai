import { cva, type VariantProps } from "class-variance-authority"

export { default as Button } from "./Button.vue"

export const buttonVariants = cva(
	"inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-lg text-sm font-medium transition-colors disabled:pointer-events-none disabled:opacity-50",
	{
		variants: {
			variant: {
				default: "bg-cp-accent text-cp-on-accent hover:opacity-90",
				outline: "border cp-line bg-cp-bg text-cp-text shadow-cp hover:bg-cp-hover",
				ghost: "text-cp-text hover:bg-cp-hover",
				destructive: "bg-cp-text-strong text-cp-bg hover:opacity-90",
			},
			size: { default: "h-9 px-4", sm: "h-8 px-3", icon: "h-9 w-9" },
		},
		defaultVariants: { variant: "default", size: "default" },
	},
)
export type ButtonVariants = VariantProps<typeof buttonVariants>
