// Extracts __("literal") calls from the SPA and the desk bundles (NEW-31).
// Frappe's own extractor is not trusted for Vue expressions, see compass_ai/gettext_skip.py.
import { readdirSync, readFileSync, statSync, writeFileSync, mkdirSync } from "node:fs"
import { dirname, join, relative, resolve } from "node:path"
import { fileURLToPath } from "node:url"

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..")
const CALL = /(?<![\w$.])(?<!function\s+)__\(\s*/g
const LITERAL = /^(["'])((?:\\.|(?!\1)[^\\\n])*)\1\s*[,)]/

function lineOf(source, index) {
	let line = 1
	for (let i = 0; i < index; i++) if (source.charCodeAt(i) === 10) line++
	return line
}

function unescape(raw) {
	return raw.replace(/\\(["'\\])/g, "$1").replace(/\\n/g, "\n")
}

function scan(source) {
	const hits = []
	for (const match of source.matchAll(CALL)) {
		const start = match.index + match[0].length
		const literal = LITERAL.exec(source.slice(start, start + 2000))
		hits.push({ index: match.index, literal })
	}
	return hits
}

export function extractStrings(source, file) {
	return scan(source)
		.filter((hit) => hit.literal)
		.map((hit) => ({ msgid: unescape(hit.literal[2]), file, line: lineOf(source, hit.index) }))
}

export function findDynamicCalls(source, file) {
	return scan(source)
		.filter((hit) => !hit.literal)
		.map((hit) => ({ file, line: lineOf(source, hit.index) }))
}

function walk(dir, exts, out = []) {
	let names = []
	try {
		names = readdirSync(dir)
	} catch {
		return out
	}
	for (const name of names) {
		if (name === "node_modules") continue
		const path = join(dir, name)
		if (statSync(path).isDirectory()) walk(path, exts, out)
		else if (exts.some((e) => name.endsWith(e))) out.push(path)
	}
	return out
}

function sources() {
	return [
		...walk(join(ROOT, "frontend/src"), [".vue", ".ts"]),
		...walk(join(ROOT, "compass_ai/public/js"), [".js"]),
	]
}

function quote(text) {
	return `"${text.replace(/\\/g, "\\\\").replace(/"/g, '\\"').replace(/\n/g, "\\n")}"`
}

function main(mode) {
	const files = sources()
	if (mode === "--check") {
		const bad = files.flatMap((f) => findDynamicCalls(readFileSync(f, "utf8"), relative(ROOT, f)))
		for (const b of bad) console.error(`${b.file}:${b.line}: __() needs a plain string literal`)
		process.exit(bad.length ? 1 : 0)
	}
	if (mode === "--write") {
		const entries = new Map()
		for (const f of files) {
			for (const e of extractStrings(readFileSync(f, "utf8"), relative(ROOT, f))) {
				const refs = entries.get(e.msgid) ?? []
				refs.push(`${e.file}:${e.line}`)
				entries.set(e.msgid, refs)
			}
		}
		const body = [...entries.keys()]
			.sort()
			.map((id) => `#: ${entries.get(id).join(" ")}\nmsgid ${quote(id)}\nmsgstr ""\n`)
			.join("\n")
		const head = 'msgid ""\nmsgstr ""\n"Content-Type: text/plain; charset=UTF-8\\n"\n"Project-Id-Version: compass_ai\\n"\n\n'
		mkdirSync(join(ROOT, "compass_ai/locale"), { recursive: true })
		writeFileSync(join(ROOT, "compass_ai/locale/frontend.pot"), head + body)
		return
	}
	console.error("usage: extract-vue-strings.mjs --check | --write")
	process.exit(2)
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main(process.argv[2])
