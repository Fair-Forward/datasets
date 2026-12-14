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
  project('desc-hit', { title: 'Coastal data', description: 'Covers a mangrove belt.' }),
  project('sdg7', { title: 'Grid planning', sdgs: ['SDG 7'] }),
  project('sdg13', { title: 'Flood records', sdgs: ['SDG 13'] }),
  project('sdg2-text', { title: 'Seeds', description: 'Supports SDG 2 targets.' }),
  project('cc4', { title: 'Speech set', license: 'CC-BY 4.0' }),
  project('cc3', { title: 'Text set', license: 'CC-BY-SA 3.0' }),
  project('geo', { title: 'Plots', data_types: ['Geospatial'] })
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

test('an SDG is one word, matched whole', () => {
  assert.deepEqual(ids('SDG 7'), ['sdg7'])
  assert.deepEqual(ids('sdg 2'), ['sdg2-text'])
  assert.deepEqual(ids('SDG 1'), [])
})

test('a number counts, as a whole word', () => {
  assert.deepEqual(ids('CC BY 4.0'), ['cc4'])
})

test('a longer word also matches inside a word', () => {
  assert.ok(ids('spatial').includes('geo'))
})

test('the word being typed matches from its first two letters', () => {
  assert.ok(ids('ma').includes('title-hit'))
  assert.ok(ids('crop ma').includes('sat'))
  assert.deepEqual(ids('ma crop'), [])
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
  for (const q of ['satellite', 'satellite imagery', 'Kenya', 'speech', 'Sentinel', 'CC-BY', 'spatial', 'SDG 7']) {
    const found = new Set(searchProjects(realIndex, q).keys())
    for (const p of catalog.projects.filter(p => substringMatch(p, q))) {
      assert.ok(found.has(p.id), `${q}: ${p.id}`)
    }
  }
})

test('a word ending in -se keeps its e when plural', () => {
  for (const [plural, singular] of [['uses', 'use'], ['licenses', 'license'], ['diseases', 'disease'], ['purposes', 'purpose']]) {
    assert.equal(stem(plural), stem(singular), plural)
  }
  for (const [plural, singular] of [['classes', 'class'], ['boxes', 'box'], ['matches', 'match'], ['wishes', 'wish']]) {
    assert.equal(stem(plural), stem(singular), plural)
  }
})

test('a plural in -ses still finds the singular of a word ending in s', () => {
  const idx = buildSearchIndex([project('bias', { description: 'Checks for gender bias.' }),
    project('gas', { description: 'Measures gas flaring.' })])
  assert.deepEqual([...searchProjects(idx, 'biases').keys()], ['bias'])
  assert.deepEqual([...searchProjects(idx, 'gases').keys()], ['gas'])
})
