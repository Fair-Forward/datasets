// Word search over the catalog: every typed word must appear somewhere in a project, in any order,
// forgiving word endings, a word typed only in part (or found inside a longer word), and one typo in
// a word the catalog does not contain. Ranking weighs where each word was found. Pure functions; the page builds the index once.

// How much a match counts, by where it was found.
export const FIELD_WEIGHTS = { title: 10, tags: 8, description: 4, details: 2, other: 1 }

const FIELDS = {
  title: p => [p.title],
  tags: p => [...(p.data_types || []), ...(p.countries || []), ...(p.sdgs || [])],
  description: p => [p.description],
  details: p => [p.data_characteristics, p.model_characteristics, p.how_to_use],
  other: p => [p.organizations, p.authors, p.contact, p.license, p.access_note_markdown]
}

// How much a match counts, by how close the word is.
const EXACT = 1
const PREFIX = 0.8
const INFIX = 0.6
const TYPO = 0.5

const MIN_WORD = 2 // shorter query words ("a", the "c" of "C++") are ignored; single digits are not
const MIN_PREFIX = 3
const MIN_PREFIX_TYPING = 2 // the last word, still being typed: "ma" already finds "mangrove"
const MIN_INFIX = 6 // "spatial" finds "geospatial"
const MIN_TYPO = 5

// Numbers and SDGs match only whole: "SDG 1" must not find "SDG 13", nor "4" find "40".
const exactOnly = (word) => /^\d+$/.test(word) || /^sdg\d+$/.test(word)

export const tokenize = (text) =>
  String(text || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter(Boolean)
    .reduce(joinSdgNumbers, [])

// "SDG 7" is one word ("sdg7"), so it never matches every project that holds a 7.
function joinSdgNumbers (words, word) {
  const last = words.length - 1
  if (/^\d+$/.test(word) && words[last] === 'sdg') words[last] = `sdg${word}`
  else words.push(word)
  return words
}

// One light suffix rule per word, so "satellites" meets "satellite" and "countries" meets "country".
export const stem = (word) => {
  if (word.length > 4 && word.endsWith('ies')) return word.slice(0, -3) + 'y'
  if (word.endsWith('sses')) return word.slice(0, -2)
  // -es only after x, z, ch, sh: after a single s the e is the word's own (uses, licenses)
  if (/(x|z|ch|sh)es$/.test(word)) return word.slice(0, -2)
  if (word.length > 3 && word.endsWith('s') && !word.endsWith('ss')) return word.slice(0, -1)
  if (word.length > 5 && word.endsWith('ing')) return word.slice(0, -3)
  if (word.length > 4 && word.endsWith('ed')) return word.slice(0, -2)
  return word
}

// True when b is a one insertion, deletion, substitution or neighbour swap away from a.
const oneEditApart = (a, b) => {
  if (a === b || Math.abs(a.length - b.length) > 1) return false
  if (a.length === b.length) {
    const diffs = []
    for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) diffs.push(i)
    if (diffs.length === 1) return true
    const [i, j] = diffs
    return diffs.length === 2 && j === i + 1 && a[i] === b[j] && a[j] === b[i]
  }
  const [short, long] = a.length < b.length ? [a, b] : [b, a]
  let i = 0
  while (i < short.length && short[i] === long[i]) i++
  return short.slice(i) === long.slice(i + 1)
}

export const buildSearchIndex = (projects = []) => {
  const tokens = new Set()
  const stems = new Set()
  const entries = projects.map(p => {
    const fields = {}
    for (const [name, pick] of Object.entries(FIELDS)) {
      const words = pick(p).flatMap(tokenize)
      const field = { tokens: new Set(words), stems: new Set(words.map(stem)) }
      words.forEach(w => tokens.add(w))
      field.stems.forEach(s => stems.add(s))
      fields[name] = field
    }
    return { id: p.id, fields }
  })
  return { entries, tokens, stems }
}

// The best closeness factor with which one field holds a query word, or 0.
const fieldMatch = (field, word, typoStems, minPrefix) => {
  if (field.stems.has(word)) return EXACT
  if (exactOnly(word)) return 0
  if (word.length >= minPrefix) {
    for (const t of field.tokens) if (t.startsWith(word)) return PREFIX
  }
  if (word.length >= MIN_INFIX) {
    for (const t of field.tokens) if (t.includes(word)) return INFIX
  }
  if (typoStems) {
    for (const s of typoStems) if (field.stems.has(s)) return TYPO
  }
  return 0
}

// Catalog stems one edit away, only for a long word the catalog holds neither whole nor as a prefix,
// so a real word ("solar") is never bent into another ("polar").
const typoCandidates = (index, word) => {
  if (word.length < MIN_TYPO || exactOnly(word) || index.stems.has(word)) return null
  for (const t of index.tokens) if (t.startsWith(word) || (word.length >= MIN_INFIX && t.includes(word))) return null
  const near = [...index.stems].filter(s => oneEditApart(word, s))
  return near.length ? near : null
}

// Project id -> score for the projects holding every query word, or null when the query has no
// usable word (then nothing is filtered).
export const searchProjects = (index, query) => {
  const raw = tokenize(query).filter(w => w.length >= MIN_WORD || /^\d$/.test(w))
  const typed = raw.map(stem)
  const words = [...new Set(typed)]
  if (words.length === 0) return null
  const typing = typed[typed.length - 1]
  const typos = new Map(words.map(w => [w, typoCandidates(index, w)]))
  // After a single s, -es is usually the word's own e (uses, licenses), which stem keeps, but it can
  // also be the plural of a word ending in s (biases, gases): that reading is tried as well.
  const plurals = new Map(raw.filter(w => /[^s]ses$/.test(w) && w.length - 2 >= MIN_PREFIX)
    .map(w => [stem(w), w.slice(0, -2)]))
  const scores = new Map()
  for (const { id, fields } of index.entries) {
    let total = 0
    for (const word of words) {
      let best = 0
      for (const [name, field] of Object.entries(fields)) {
        const minPrefix = word === typing ? MIN_PREFIX_TYPING : MIN_PREFIX
        let factor = fieldMatch(field, word, typos.get(word), minPrefix)
        const plural = plurals.get(word)
        if (plural) factor = Math.max(factor, fieldMatch(field, plural, null, minPrefix))
        if (factor) best = Math.max(best, FIELD_WEIGHTS[name] * factor)
      }
      if (best === 0) { total = 0; break }
      total += best
    }
    if (total > 0) scores.set(id, total)
  }
  return scores
}
