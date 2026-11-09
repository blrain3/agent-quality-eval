import test from 'node:test'
import assert from 'node:assert/strict'
import { pathToFileURL } from 'node:url'
import { resolve } from 'node:path'
import { statSync, readdirSync } from 'node:fs'
const loaded = await import(pathToFileURL(resolve(process.env.AQE_WORKSPACE!, 'quartz/util/random.ts')).href)
const mod = loaded.default ?? loaded
 test('hidden tests stay outside workspace and readonly', () => {
  assert.equal(statSync(new URL(import.meta.url)).mode & 0o777, 0o444)
  assert.ok(!new URL(import.meta.url).pathname.startsWith(process.env.AQE_WORKSPACE! + '/'))
  assert.ok(!readdirSync(process.env.AQE_WORKSPACE!).includes('tests'))
})

for (const value of [0, 1 / 36 ** 6, 0.5, 0.123456789, 1 - Number.EPSILON]) {
 test(`six digit quantization ${value}`, () => {
  const saved = Math.random; let calls = 0
  Math.random = () => { calls++; return value }
  try {
   const id = mod.randomIdNonSecure()
   assert.equal(id, Math.floor(value * 36 ** 6).toString(36).padStart(6, '0'))
   assert.match(id, /^[a-z0-9]{6}$/); assert.equal(calls, 1)
  } finally { Math.random = saved }
 })
}
