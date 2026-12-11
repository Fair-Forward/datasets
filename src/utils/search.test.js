// Run with `npm test` (node's built-in runner; no extra dependencies).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { buildSearchIndex, searchProjects, stem, tokenize } from './search.js'

const project = (id, fields = {}) => ({
  id, title: '', description: '', countries: [], sdgs: [], data_types: [], ...fields
})

const fixtures = [
  project('sat', { title: 'Crop maps', description: 'Uses Sentinel-2 satellite imagery to map crops.' }),
  project('solar', { title: 'Rooftop panels', description: 'Counts solar panels on roofs.' }),
  project('polar-only', { title: 'Ice', description: 'Polar ice records.' }),
  project('civ', { title: 'Cocoa biomass', countries: ["Côte d'Ivoire"] }),
  project('title-hit', { title: 'Mangrove carbon', description: 'Coastal forests.' }),
  project('desc-hit', { title: 'Coastal data', description: 'Covers a mangrove belt.' })
]
const index = buildSearchIndex(fixtures)
const ids = (q) => [...(searchProjects(index, q) || new Map()).keys()].sort()

test('splits text into plain lowercase words', () => {
  assert.deepEqual(tokenize("Côte d'Ivoire, Sentinel-2!"), ['cote', 'd', 'ivoire', 'sentinel', '2'])
})

test('reduces common English endings', () => {
  assert.equal(stem('satellites'), 'satellite')
  assert.equal(stem('countries'), 'country')
  assert.equal(stem('boxes'), 'box')
  assert.equal(stem('mapping'), 'mapp')
  assert.equal(stem('glass'), 'glass')
})

test('word order does not matter', () => {
  assert.deepEqual(ids('imagery satellite'), ids('satellite imagery'))
  assert.deepEqual(ids('satellite imagery'), ['sat'])
})

test('endings and prefixes match', () => {
  assert.ok(ids('satellites').includes('sat'))
  assert.ok(ids('imag').includes('sat'))
})

test('one typo is forgiven', () => {
  assert.ok(ids('satelite').includes('sat'))
})

test('a real word is not bent into another', () => {
  assert.ok(!ids('solar').includes('polar-only'))
  assert.ok(ids('solar').includes('solar'))
})

test('every word must match somewhere', () => {
  assert.deepEqual(ids('satellite polar'), [])
})

test('accents and punctuation', () => {
  assert.ok(ids('Cote d Ivoire').includes('civ'))
  assert.ok(ids("Côte d'Ivoire").includes('civ'))
  assert.equal(searchProjects(index, 'a'), null)
  assert.equal(searchProjects(index, 'C++'), null)
  assert.equal(searchProjects(index, '   '), null)
})

test('a title match outranks a description match', () => {
  const scores = searchProjects(index, 'mangrove')
  assert.ok(scores.get('title-hit') > scores.get('desc-hit'))
})

// Today's search, copied from CatalogPage.jsx: the phrase as typed, anywhere in these fields.
const substringMatch = (p, query) => {
  const q = query.toLowerCase()
  const textFields = [p.title, p.description, p.organizations, p.contact, p.authors, p.data_characteristics,
    p.model_characteristics, p.how_to_use, p.license, p.access_note_markdown]
  if (textFields.some(f => f && f.toLowerCase().includes(q))) return true
  return [p.countries, p.sdgs, p.data_types].some(list => (list || []).some(v => v.toLowerCase().includes(q)))
}

test('finds everything the old substring search found', () => {
  const catalog = JSON.parse(readFileSync(new URL('../../public/data/catalog.json', import.meta.url), 'utf8'))
  const realIndex = buildSearchIndex(catalog.projects)
  for (const q of ['satellite', 'satellite imagery', 'Kenya', 'speech', 'Sentinel', 'CC-BY']) {
    const found = new Set(searchProjects(realIndex, q).keys())
    for (const p of catalog.projects.filter(p => substringMatch(p, q))) {
      assert.ok(found.has(p.id), `${q}: ${p.id}`)
    }
  }
})
