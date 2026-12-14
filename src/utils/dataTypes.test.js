// Run with `npm test` (node's built-in runner; no extra dependencies).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { cardTypeLabel, IMAGERY_TYPES } from './dataTypes.js'

test('lists the imagery tags', () => {
  assert.deepEqual(IMAGERY_TYPES, ['Satellite Imagery', 'Drone Imagery'])
})

test('an imagery tag leads the card label', () => {
  assert.equal(cardTypeLabel(['Geospatial', 'Satellite Imagery']), 'Satellite Imagery +1')
  assert.equal(cardTypeLabel(['Geospatial', 'Images']), 'Geospatial +1')
  assert.equal(cardTypeLabel(['Images']), 'Images')
  assert.equal(cardTypeLabel([]), null)
})
