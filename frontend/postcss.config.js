import autoprefixer from "autoprefixer"
import tailwindcss from "tailwindcss"

// Two Tailwind generations share this build. Settings pages use Tailwind 3 (Frappe UI preset, this
// plugin). The chat page and the desk bubble use Tailwind 4 through @tailwindcss/vite, and Tailwind 3
// throws on its compiled output (`@layer` without `@tailwind`), so it must not see those files.
const TAILWIND_4_FILES = /[\\/]src[\\/](chat[\\/]|styles[\\/]panel\.css)/

function skipFor(pattern, plugin) {
	return {
		postcssPlugin: "compass-skip-for",
		plugins: plugin.plugins.map((run) => (root, result) => (pattern.test(result.opts.from ?? "") ? undefined : run(root, result))),
	}
}

export default {
	plugins: [skipFor(TAILWIND_4_FILES, tailwindcss()), autoprefixer()],
}
