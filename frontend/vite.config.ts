/// <reference types="vitest/config" />
import path from "node:path"
import tailwindcss from "@tailwindcss/vite"
import vue from "@vitejs/plugin-vue"
import { defineConfig, type Plugin } from "vite"

// @tailwindcss/vite compiles every CSS file with Tailwind directives, including the Tailwind 3 base.css of the
// settings pages. Only the chat and bubble stylesheets may go through it (their ids match this pattern).
const TAILWIND_4_CSS = /[\\/]src[\\/](chat[\\/]styles[\\/]|styles[\\/]panel\.css)/

function onlyForChatCss(plugin: Plugin): Plugin {
	const transform = plugin.transform
	if (!transform) return plugin
	const handler = typeof transform === "function" ? transform : transform.handler
	const guarded = function (this: unknown, ...args: Parameters<typeof handler>) {
		return TAILWIND_4_CSS.test(args[1]) ? handler.apply(this as never, args) : null
	}
	return { ...plugin, transform: typeof transform === "function" ? guarded : { ...transform, handler: guarded } }
}

const site = process.env.COMPASS_SITE_URL ?? "http://localhost:8000"

export default defineConfig({
	plugins: [vue(), ...tailwindcss().map(onlyForChatCss)],
	base: "/assets/compass_ai/frontend/",
	resolve: { alias: { "@": path.resolve(import.meta.dirname, "src") } },
	build: {
		outDir: "../compass_ai/public/frontend",
		emptyOutDir: true,
		manifest: true,
		chunkSizeWarningLimit: 1500,
		rollupOptions: { input: {
				main: "src/main.ts",
				chat: "src/chat/main.ts",
				bubble: "src/bubble.ts",
				fonts: "src/styles/fonts.css",
			} },
	},
	server: {
		proxy: {
			"/api": site,
			"/assets": site,
			"/socket.io": { target: site, ws: true },
		},
	},
	test: {
		environment: "jsdom",
		// frappe-ui ships extensionless ESM imports that Node cannot load, so Vite has to transform it.
		server: { deps: { inline: ["frappe-ui"] } },
		include: ["test/**/*.test.ts"],
		setupFiles: ["test/setup.ts"],
		coverage: { provider: "v8", include: ["src/**/*.ts"] },
	},
})
