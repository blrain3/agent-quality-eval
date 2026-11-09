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

const theme = (header: any, body: any = 'Body', code: any = 'Code') => ({typography:{header,body,code}})
for (const [spec, expected] of [
 ['A & B+中文', 'A%20%26%20B%2B%E4%B8%AD%E6%96%87:wght@400;700'],
 [{name:'Solo',weights:[500]}, 'Solo:wght@500'],
 [{name:'Sort',weights:[700,400,700,1000]}, 'Sort:wght@400;700;1000'],
 [{name:'Italic',weights:[700,400],includeItalic:true}, 'Italic:ital,wght@0,400;0,700;1,400;1,700'],
 [{name:'Empty Name',weights:[]}, 'Empty%20Name'],
 [{name:'Empty',weights:[],includeItalic:true}, 'Empty:ital'],
] as const) test(`family ${expected}`, () => {
 const t = theme(spec); const before = JSON.stringify(t)
 const url = mod.googleFontHref(t)
 assert.equal(url, `https://fonts.googleapis.com/css2?family=${expected}&family=Body:ital,wght@0,400;0,600;1,400;1,600&family=Code:wght@400;600&display=swap`)
 assert.equal(JSON.stringify(t), before)
})
