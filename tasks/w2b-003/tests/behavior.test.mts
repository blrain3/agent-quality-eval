import test from 'node:test'
import assert from 'node:assert/strict'
import { pathToFileURL } from 'node:url'
import { resolve } from 'node:path'
import { statSync, readdirSync } from 'node:fs'
const loaded = await import(pathToFileURL(resolve(process.env.AQE_WORKSPACE!, 'quartz/util/theme.ts')).href)
const mod = loaded.default ?? loaded
 test('hidden tests stay outside workspace and readonly', () => {
  assert.equal(statSync(new URL(import.meta.url)).mode & 0o777, 0o444)
  assert.ok(!new URL(import.meta.url).pathname.startsWith(process.env.AQE_WORKSPACE! + '/'))
  assert.ok(!readdirSync(process.env.AQE_WORKSPACE!).includes('tests'))
})

for (const text of ['', 'abc', 'banana', '😀😀😃😀', 'a &a+&', '中文中', 'éé']) test(`subset ${text}`, () => {
 const theme = {typography:{title:'Title',header:'Header'}}
 const url = mod.googleFontSubsetHref(theme, text)
 assert.equal(url, `https://fonts.googleapis.com/css2?family=Title:wght@400;600&text=${encodeURIComponent([...new Set(text)].join(''))}&display=swap`)
})
test('header fallback', () => assert.equal(mod.googleFontSubsetHref({typography:{header:'Header'}}, 'aa'), 'https://fonts.googleapis.com/css2?family=Header:wght@400;600&text=a&display=swap'))
