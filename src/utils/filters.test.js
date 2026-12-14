// Run with `npm test` (node's built-in runner; no extra dependencies).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { EMPTY_FILTERS, filtersToParams, matchesFacets, parseFilters, typeOptions, withKnownValues } from './filters.js'

test('reads repeated parameters', () => {
  assert.deepEqual(parseFilters(new URLSearchParams('sdg=SDG%202&sdg=SDG%2013')).sdg, ['SDG 2', 'SDG 13'])
})

test('keeps the Insights links working', () => {
  const f = parseFilters(new URLSearchParams('region=Kenya&sdg=SDG%202'))
  assert.deepEqual([f.country, f.sdg], [['Kenya'], ['SDG 2']])
  assert.deepEqual(parseFilters(new URLSearchParams('country=Kenya&region=Kenya')).country, ['Kenya'])
})

test('an empty address gives the empty filters', () => {
  assert.deepEqual(parseFilters(new URLSearchParams('')), EMPTY_FILTERS)
})

test('round-trips through the URL', () => {
  const f = {
    ...EMPTY_FILTERS, search: 'satellite', sdg: ['SDG 2'], dataType: ['Satellite Imagery', 'Drone Imagery'],
    country: ['Kenya', 'Uganda'], status: 'active'
  }
  assert.deepEqual(parseFilters(filtersToParams(f)), f)
  assert.equal(filtersToParams(EMPTY_FILTERS).toString(), '')
  assert.equal(filtersToParams({ ...EMPTY_FILTERS, country: ['Kenya'] }).toString(), 'region=Kenya')
})

test('OR within a filter, AND across filters', () => {
  const p = { sdgs: ['SDG 13'], data_types: ['Geospatial'], countries: ['Uganda'], maturity_tags: [] }
  assert.equal(matchesFacets(p, { ...EMPTY_FILTERS, country: ['Kenya', 'Uganda'] }), true)
  assert.equal(matchesFacets(p, { ...EMPTY_FILTERS, country: ['Uganda'], sdg: ['SDG 2'] }), false)
  assert.equal(matchesFacets(p, EMPTY_FILTERS), true)
})

test('maturity stays a single choice', () => {
  const p = { sdgs: [], data_types: [], countries: [], maturity_tags: ['dataset', 'model'] }
  assert.equal(matchesFacets(p, { ...EMPTY_FILTERS, maturity: 'model' }), true)
  assert.equal(matchesFacets(p, { ...EMPTY_FILTERS, maturity: 'pilot' }), false)
})

test('drops a value the catalog no longer offers', () => {
  const f = withKnownValues({ ...EMPTY_FILTERS, dataType: ['Geospatial/Remote Sensing', 'Voice'] },
    { sdgs: [], data_types: ['Voice'], countries: [] })
  assert.deepEqual(f.dataType, ['Voice'])
})

test('nests imagery under Geospatial', () => {
  assert.deepEqual(typeOptions(['Voice', 'Satellite Imagery', 'Geospatial', 'Drone Imagery', 'Images']), [
    { value: 'Geospatial', depth: 0 }, { value: 'Satellite Imagery', depth: 1 }, { value: 'Drone Imagery', depth: 1 },
    { value: 'Images', depth: 0 }, { value: 'Voice', depth: 0 }])
  assert.deepEqual(typeOptions(['Drone Imagery', 'Text']), [{ value: 'Drone Imagery', depth: 0 }, { value: 'Text', depth: 0 }])
})

test('the empty filters cannot be changed in place', () => {
  for (const key of ['sdg', 'dataType', 'country']) assert.ok(Object.isFrozen(EMPTY_FILTERS[key]), key)
})
