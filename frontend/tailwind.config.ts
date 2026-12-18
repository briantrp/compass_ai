import type { Config } from "tailwindcss"
import preset, { content as frappeContent } from "frappe-ui/tailwind"

const cp = (name: string) => `var(--cp-${name})`

export default {
	presets: [preset],
	// the chat entries are Tailwind 4 (chat/styles/chat.css); their sources must not widen this CSS
	content: ["./index.html", "./src/**/*.{vue,ts}", "!./src/chat/**", "!./src/components/ai-elements/**", "!./src/bubble.ts", ...frappeContent],
	darkMode: ["selector", '[data-theme="dark"]'],
	theme: {
		extend: {
			colors: {
				cp: {
					bg: cp("bg"),
					"bg-deep": cp("bg-deep"),
					accent: cp("accent"),
					teal: cp("teal"),
					blue: cp("blue"),
					sky: cp("sky"),
					text: cp("text"),
					"text-strong": cp("text-strong"),
					"on-accent": cp("on-accent"),
					"secondary-bg": cp("secondary-bg"),
					"secondary-text": cp("secondary-text"),
					canvas: cp("canvas"),
					tint: cp("tint"),
					success: cp("success"),
					danger: cp("danger"),
					"tint-line": cp("tint-line"),
					"accent-hover": cp("accent-hover"),
					line: cp("line"),
					hover: cp("hover"),
					subtle: cp("subtle"),
					"success-on-dark": cp("success-on-dark"),
				},
			},
			// the Frappe UI preset replaces the radius scale with numbered steps: without this rounded-xl/2xl/3xl are square
			borderRadius: {
				none: "0",
				sm: "0.125rem",
				DEFAULT: "0.25rem",
				md: "0.375rem",
				lg: "0.5rem",
				xl: "0.75rem",
				"2xl": "1rem",
				"3xl": "1.5rem",
				full: "9999px",
			},
			boxShadow: { cp: "var(--cp-shadow)", "cp-lg": "var(--cp-shadow-lg)" },
			fontFamily: {
				heading: ['"Onest Variable"', "ui-sans-serif", "system-ui", "sans-serif"],
				body: ['"Figtree Variable"', "ui-sans-serif", "system-ui", "sans-serif"],
			},
		},
	},
} satisfies Config
