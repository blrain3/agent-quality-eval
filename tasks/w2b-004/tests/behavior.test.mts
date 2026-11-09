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

test('plain and empty stylesheet', async () => {
 for (const css of ['', 'body { color: red }']) assert.deepEqual(await mod.processGoogleFonts(css, 'site.test'), {processedStylesheet:css,fontFiles:[]})
})
for (const [format, ext] of [['woff2','woff2'], ['WOFF','woff'], ['truetype','ttf'], ['opentype','otf']]) test(`format ${format}`, async () => {
 const url = 'https://fonts.gstatic.com/s/name/font.v2.woff2?q=1#x'
 const css = `src: url( "${url}" ) format( "${format}" );`
 assert.deepEqual(await mod.processGoogleFonts(css, 'site.test'), {
  processedStylesheet:css.replace(url, `https://site.test/static/fonts/font.v2.${ext}`),
  fontFiles:[{url,filename:'font.v2',extension:ext}],
 })
})
test('deduplicate metadata but rewrite every occurrence', async () => {
 const url='https://fonts.gstatic.com/s/a/file.woff2'
 const css=`url(${url}) format('woff2'); url('${url}') format('woff2'); url(${url}?v=2) format('woff2');`
 const result=await mod.processGoogleFonts(css,'host')
 assert.equal(result.fontFiles.length,2)
 assert.deepEqual(result.fontFiles.map((f:any)=>f.url), [url,url+'?v=2'])
 assert.equal(result.processedStylesheet, "url(https://host/static/fonts/file.woff2) format('woff2'); url('https://host/static/fonts/file.woff2') format('woff2'); url(https://host/static/fonts/file.woff2) format('woff2');")
})
test('unsupported URLs and formats unchanged', async () => {
 const css="url(https://other.test/a.woff2) format('woff2'); url(https://fonts.gstatic.com/a.eot) format('embedded');"
 assert.deepEqual(await mod.processGoogleFonts(css,'host'), {processedStylesheet:css,fontFiles:[]})
})
