# Findability Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make every theme findable: correct data-type tags (Satellite Imagery, Geospatial), multi-choice filters, word search that ignores word order and endings, and meaning search that runs in the visitor's browser.

**Architecture:** Four parts, one branch and pull request each, in order. Part 1 fixes the tags in the master Sheet and teaches the validator the vocabulary. Part 2 turns type, SDG and country into list filters kept in the URL. Part 3 replaces the substring filter with a small in-browser index. Part 4 adds a self-hosted embedding model in a Web Worker, project vectors computed at build time, and a "Related" group under the direct matches.

**Tech Stack:** React 18 + Vite 5 (JSX, `node --test`), Python 3 (pandas, gspread, unittest), `@huggingface/transformers` 4.3.2 (browser and Node), ONNX int8 sentence-embedding models from Hugging Face.

**Spec:** `specs/2026-12-09-findability-design.md` (read it first; this plan argues from it).

## Global Constraints

- Static GitHub Pages, no server. Any change under `src/` is followed by `npm run build`, and the rebuilt `docs/` goes in the same commit.
- Six page heads share one CSP; `python scripts/check_head_parity.py` must pass after any head change.
- No new secrets; the team rebuilds through GitHub Actions.
- Sheet writes fail closed: exact header match, protected cells and formulas skipped, a reviewed dry run before any write.
- Visual language: DESIGN.md ("Open Press") and `src/styles/tokens.css`: white paper, square corners, hairline borders, no shadow on resting surfaces, emerald only for action, Hanken Grotesk only.
- Generated files are byte-identical when re-run without data changes.
- Public copy: short and plain, no slogans, no em dashes (use an en dash or rephrase), no emojis.
- Commits and PRs never mention AI tooling.
- At runtime the model and its runtime come from our own origin only; nothing is requested from huggingface.co or jsDelivr.
- Nothing of the meaning search loads until the visitor types a search; the main bundle does not grow by the model library.
- Tests: `npm test` and `python -m unittest discover -s scripts/tests -t scripts`.
- Work on a branch per part (`findability/tags`, `findability/filters`, `findability/word-search`, `findability/meaning-search`); never commit to `main`.

## Review Focus

1. A shared link carrying a tag value that no longer exists (`?dataType=Geospatial%2FRemote%20Sensing`): the value is ignored and the catalog shows, not an empty grid. Pinned in Task 4.
2. Queries of single letters, symbols or accents ("a", "C++", "Côte d'Ivoire"): no crash; one-letter words ignored; accented and plain spellings match. Pinned in Task 6.
3. A real word one letter from another real word ("solar" / "polar"): no fuzzy match when the typed word exists in the catalog. Pinned in Task 6.
4. Meaning search unavailable (Save-Data on, no WebAssembly, model file missing): direct matches alone, no error shown. Pinned in Task 11.
5. Fast typing: a reply for an older query arriving after a newer one is discarded. Pinned in Task 11.

---

## Part 1: Tags (branch `findability/tags`)

### Task 1: The validator knows the tag vocabulary

**Files:**
- Modify: `scripts/utils.py` (next to `KNOWN_COUNTRIES`)
- Modify: `scripts/validate_data.py:22-60` (column constant and alias), `scripts/validate_data.py:341-443` (`build_row_notes`)
- Test: `scripts/tests/test_data_type_note.py`

**Interfaces:**
- Produces: `KNOWN_DATA_TYPES = ('Drone Imagery', 'Geospatial', 'Images', 'Meteorological', 'Other', 'Satellite Imagery', 'Tabular', 'Text', 'Voice')` in `scripts/utils.py`; `data_type_note(cell) -> str | None` and `COL_DATA_TYPE = 'Data Type'` in `scripts/validate_data.py`.

- [ ] **Step 1: Write the failing tests** (import `validate_data` under the `argv` patch, as `test_validate_notes.py` does)

```python
def test_known_values_need_no_note(self):
    self.assertIsNone(validate_data.data_type_note('Satellite Imagery, Geospatial, Images'))
    self.assertIsNone(validate_data.data_type_note('Drone Imagery; Tabular'))
def test_unknown_values_are_named_with_the_valid_list(self):
    note = validate_data.data_type_note('Geospatial/Remote Sensing, Meterological')
    self.assertIn("'Geospatial/Remote Sensing'", note); self.assertIn("'Meterological'", note)
    self.assertIn('Valid entries: Drone Imagery, Geospatial, Images', note)
def test_satellite_needs_geospatial(self):
    self.assertIn('add Geospatial', validate_data.data_type_note('Satellite Imagery, Tabular'))
def test_drone_alone_is_fine(self):
    self.assertIsNone(validate_data.data_type_note('Drone Imagery'))
def test_empty_cell_gets_no_note(self):
    self.assertIsNone(validate_data.data_type_note('')); self.assertIsNone(validate_data.data_type_note(float('nan')))
```

- [ ] **Step 2: Run and see them fail**

Run: `python -m unittest discover -s scripts/tests -t scripts -p 'test_data_type_note.py'`
Expected: FAIL, `AttributeError: module 'validate_data' has no attribute 'data_type_note'`

- [ ] **Step 3: Implement**

Split the cell on `,` and `;` exactly as `generate_catalog_data.py:444` does. Note text, joined with `\n` when both apply:
- unknown: `Unrecognized data type(s): 'A', 'B'.\nValid entries: ` + `', '.join(KNOWN_DATA_TYPES)`
- satellite without geospatial: `Satellite Imagery is always tied to places on a map: add Geospatial to this cell.`

Add `COL_DATA_TYPE: ["Data Type", "Type", "Type of Data"]` to `COLUMN_ALIASES` (same aliases as `build_and_sync.py:477`) and set `notes[COL_DATA_TYPE]` in `build_row_notes` when the helper returns text. A protected cell keeps today's handling (the batch error is printed).

- [ ] **Step 4: Run all Python tests**

Run: `python -m unittest discover -s scripts/tests -t scripts`
Expected: all pass

- [ ] **Step 5: Commit** `scripts/utils.py scripts/validate_data.py scripts/tests/test_data_type_note.py` with message `Validate data-type tags against the catalog vocabulary`

### Task 2: Tag names in code, and the card shows the imagery tag first

**Files:**
- Create: `src/utils/dataTypes.js`, `src/utils/dataTypes.test.js`
- Modify: `src/components/ProjectCard.jsx:54-56`, `scripts/download_placeholder_images.py:173-178`, `scripts/generate_api.py:169`

**Interfaces:**
- Produces: `IMAGERY_TYPES = ['Satellite Imagery', 'Drone Imagery']`; `cardTypeLabel(dataTypes: string[]) -> string | null`.

- [ ] **Step 1: Write the failing test**

```js
test('an imagery tag leads the card label', () => {
  assert.equal(cardTypeLabel(['Geospatial', 'Satellite Imagery']), 'Satellite Imagery +1')
  assert.equal(cardTypeLabel(['Geospatial', 'Images']), 'Geospatial +1')
  assert.equal(cardTypeLabel(['Images']), 'Images')
  assert.equal(cardTypeLabel([]), null)
})
```

- [ ] **Step 2: Run** `npm test`. Expected: FAIL, cannot find module `./dataTypes.js`
- [ ] **Step 3: Implement** `cardTypeLabel`, use it for `typeLabel` in `ProjectCard.jsx`. In `DATA_TYPE_MODIFIERS` replace the keys `Geospatial/Remote Sensing` and `Meterological` with `"Satellite Imagery": "satellite aerial view"` and `"Geospatial": "map landscape"`, keep `Drone Imagery` and `Meteorological`. In `generate_api.py:169` the note becomes `Such as Voice or Satellite Imagery.`
- [ ] **Step 4: Verify** `npm test` passes; `python scripts/generate_api.py && git diff --stat public/api` shows only `public/api/index.html` changed, one line; `npm run build` succeeds.
- [ ] **Step 5: Commit** the sources plus rebuilt `docs/` with message `Lead card labels with the imagery tag; update tag names in scripts`. Open PR 1; do not merge yet (Task 3, step 8 says when).

### Task 3: Retag the master Sheet (operational; two approvals by Jonas)

Nothing in this task is committed. Work in the session scratchpad.

**Interfaces:**
- Consumes: `get_gsheet_client` from `scripts/utils.py`; `KNOWN_DATA_TYPES` (Task 1).

- [ ] **Step 1: Draft `retag.json`**: `{ "<project id>": { "add": ["Satellite Imagery", "Geospatial"], "evidence": "<the sentence from the project's own text>" } }` for every addition in spec Part 1 and Appendix A, plus ui_16, ui_75, ui_6, ui_9, ui_1 (Geospatial), and the drone checks for ui_19 and ui_52. Rule: the project used pictures from that source in its data, model or tool; a passing mention does not count. List rejected candidates with a one-line reason. Read ui_40 and ui_52 in full.
- [ ] **Step 2: Gate.** Show Jonas a table (ID, title, tags today, tags after, evidence) and wait for approval or edits.
- [ ] **Step 3: Write `retag_sheet.py`** (scratchpad; run from the repo root with `PYTHONPATH=scripts`). It reads the Sheet; refuses to run unless the header row contains exactly `Project ID` and `Data Type`; refuses on duplicate IDs; for every project row builds the new cell: replace `Geospatial/Remote Sensing` with `Geospatial` and `Meterological` with `Meteorological`, add the approved tags, drop duplicates, order imagery tags, then Geospatial, then the rest in their existing order. It skips cells that start with `=`. Default is a dry run printing `ID | before | after`; `--apply` writes one cell at a time (about one per second, to stay under the API rate limit) and collects every cell the API refuses as "edit by hand". Finally it reports any cell in the column still holding a value outside `KNOWN_DATA_TYPES`.
- [ ] **Step 4: Dry run.** `PYTHONPATH=scripts python <scratchpad>/retag_sheet.py`. Expected: about 45 changed cells, no unknown values left in the "after" column.
- [ ] **Step 5: Gate.** Show Jonas the dry run; apply only after an explicit yes: `... retag_sheet.py --apply`.
- [ ] **Step 6: Jonas edits by hand** the refused cells, and the Data Type cell of the explanation row: `Valid entries: Drone Imagery, Geospatial, Images, Meteorological, Other, Satellite Imagery, Tabular, Text, Voice. Geospatial: tied to places on a map. Satellite Imagery / Drone Imagery: the project used pictures from that source (Satellite Imagery always together with Geospatial).`
- [ ] **Step 7: Re-run the dry run.** Expected: `0 changes`, no unknown values.
- [ ] **Step 8: Land it.** Jonas merges PR 1, then the sync runs: `gh workflow run update_from_google_sheets.yml`. After it finishes: `curl -s https://fair-forward.github.io/datasets/data/catalog.json | python3 -c "import json,sys; c=json.load(sys.stdin); print(c['filters']['data_types']); print(sum('Satellite Imagery' in p['data_types'] for p in c['projects']))"`. Expected: the nine `KNOWN_DATA_TYPES` and about 32. Then `git pull` on `main`.

---

## Part 2: Multi-choice filters (branch `findability/filters`, after Part 1 has landed)

### Task 4: Filter state as lists

**Files:**
- Create: `src/utils/filters.js`, `src/utils/filters.test.js`

**Interfaces:**
- Consumes: `IMAGERY_TYPES` (Task 2).
- Produces:
  - `Filters = { search: string, view: string, sdg: string[], dataType: string[], country: string[], maturity: string, status: string }`
  - `EMPTY_FILTERS` (view `'all'`, empty lists and strings)
  - `parseFilters(params: URLSearchParams) -> Filters` (country reads both `country` and `region`, de-duplicated)
  - `filtersToParams(filters: Filters) -> URLSearchParams` (writes `search`, `view` unless `'all'`, repeated `sdg`, repeated `dataType`, repeated `region` as today's URLs and Insights links do, `maturity`, `status`)
  - `withKnownValues(filters: Filters, available: { sdgs, data_types, countries }) -> Filters`
  - `matchesFacets(project, filters: Filters) -> boolean` (OR within sdg, dataType, country; AND across; empty list means no constraint; maturity as today)
  - `typeOptions(dataTypes: string[]) -> Array<{ value: string, depth: 0 | 1 }>`

- [ ] **Step 1: Write the failing tests**

```js
test('reads repeated parameters', () => {
  assert.deepEqual(parseFilters(new URLSearchParams('sdg=SDG%202&sdg=SDG%2013')).sdg, ['SDG 2', 'SDG 13'])
})
test('keeps the Insights links working', () => {
  const f = parseFilters(new URLSearchParams('region=Kenya&sdg=SDG%202'))
  assert.deepEqual([f.country, f.sdg], [['Kenya'], ['SDG 2']])
  assert.deepEqual(parseFilters(new URLSearchParams('country=Kenya&region=Kenya')).country, ['Kenya'])
})
test('round-trips through the URL', () => {
  const f = { ...EMPTY_FILTERS, search: 'satellite', sdg: ['SDG 2'], dataType: ['Satellite Imagery', 'Drone Imagery'], country: ['Kenya', 'Uganda'], status: 'active' }
  assert.deepEqual(parseFilters(filtersToParams(f)), f)
  assert.equal(filtersToParams(EMPTY_FILTERS).toString(), '')
})
test('OR within a filter, AND across filters', () => {
  const p = { sdgs: ['SDG 13'], data_types: ['Geospatial'], countries: ['Uganda'], maturity_tags: [] }
  assert.equal(matchesFacets(p, { ...EMPTY_FILTERS, country: ['Kenya', 'Uganda'] }), true)
  assert.equal(matchesFacets(p, { ...EMPTY_FILTERS, country: ['Uganda'], sdg: ['SDG 2'] }), false)
})
test('drops a value the catalog no longer offers', () => {
  const f = withKnownValues({ ...EMPTY_FILTERS, dataType: ['Geospatial/Remote Sensing', 'Voice'] }, { sdgs: [], data_types: ['Voice'], countries: [] })
  assert.deepEqual(f.dataType, ['Voice'])
})
test('nests imagery under Geospatial', () => {
  assert.deepEqual(typeOptions(['Voice', 'Satellite Imagery', 'Geospatial', 'Drone Imagery', 'Images']), [
    { value: 'Geospatial', depth: 0 }, { value: 'Satellite Imagery', depth: 1 }, { value: 'Drone Imagery', depth: 1 },
    { value: 'Images', depth: 0 }, { value: 'Voice', depth: 0 }])
  assert.deepEqual(typeOptions(['Drone Imagery', 'Text']), [{ value: 'Drone Imagery', depth: 0 }, { value: 'Text', depth: 0 }])
})
```

- [ ] **Step 2: Run** `npm test`. Expected: FAIL, cannot find module `./filters.js`
- [ ] **Step 3: Implement** the functions above.
- [ ] **Step 4: Run** `npm test`. Expected: PASS
- [ ] **Step 5: Commit** with message `Keep type, SDG and country filters as lists`

### Task 5: The multi-choice filter bar

**Files:**
- Create: `src/components/MultiSelect.jsx`
- Modify: `src/components/FilterBar.jsx`, `src/pages/CatalogPage.jsx:84-122` (state and URL), `:203-284` (filtering), `:312-314` (clear), `:392` (card SDG click), `src/styles/main.css` (near `.filter-chip`, line 611)

**Interfaces:**
- Consumes: everything Task 4 produces.
- Produces: `<MultiSelect name="type" options={[{ value, label?, depth? }]} selected={string[]} onChange={(next: string[]) => void} />`. Trigger text: `type: any` when none is selected, `type: Voice` for one, `type: 2 selected` for several.

- [ ] **Step 1: Build `MultiSelect`.** The trigger is a `button` with `aria-expanded` and `aria-controls`. The panel is a `fieldset` (legend visually hidden) of labelled native checkboxes; `depth: 1` options are indented one spacing step. The panel stays open while ticking; Escape closes it and returns focus to the trigger; a pointer-down outside or focus leaving the panel closes it. Styling follows DESIGN.md (the trigger reuses the `.filter-chip` look).
- [ ] **Step 2: Wire `FilterBar`.** Main row: the view segments, then `type` (options from `typeOptions`), `sdg`, `country`, "More filters" (maturity and status, single-choice as today), and Clear. One removable chip per selected value (`Type: …`, `Country: …`, SDG values as today); a chip removes only its value. "More filters (n)" counts maturity and status only.
- [ ] **Step 3: Wire `CatalogPage`.** `getInitialFilters` uses `parseFilters`; `handleFilterChange` writes `filtersToParams`; filtering runs `withKnownValues` against `catalogData.filters`, then `matchesFacets`; `clearAllFilters` uses `EMPTY_FILTERS`; a card's SDG click sets `sdg: [sdg]`.
- [ ] **Step 4: Check in the browser** (`npm run dev`, then Playwright):
  - `/?dataType=Satellite%20Imagery&dataType=Drone%20Imagery` shows projects with either tag; two chips.
  - `/?region=Kenya&sdg=SDG%202` (the Insights link) filters to both.
  - `/?dataType=Geospatial%2FRemote%20Sensing` shows the whole catalog.
  - Keyboard only: Tab to `type`, Enter opens, Tab through boxes, Space ticks, Escape closes with focus back on the trigger.
  - At 375 px width the panel fits on screen.
- [ ] **Step 5: Verify and commit.** `npm test`, `npm run build`, `python scripts/check_head_parity.py` all pass. Commit with rebuilt `docs/`, message `Allow several choices in the type, SDG and country filters`. Open PR 2.

---

## Part 3: Word search (branch `findability/word-search`)

### Task 6: The search index

**Files:**
- Create: `src/utils/search.js`, `src/utils/search.test.js`

**Interfaces:**
- Produces:
  - `tokenize(text: string) -> string[]` (NFD, strip combining marks, lowercase, split on `/[^a-z0-9]+/`)
  - `stem(word: string) -> string`, rules in this order: `ies`→`y` (length > 4); `sses`→`ss`; drop `es` after `s`, `x`, `z`, `ch`, `sh`; drop a final `s` unless the word ends in `ss` (length > 3); drop `ing` (length > 5); drop `ed` (length > 4)
  - `FIELD_WEIGHTS = { title: 10, tags: 8, description: 4, details: 2, other: 1 }`, where tags are data types, countries and SDGs; details are data characteristics, model characteristics and how to use; other is organizations, authors, contact, license and access note
  - `buildSearchIndex(projects) -> SearchIndex`
  - `searchProjects(index: SearchIndex, query: string) -> Map<string, number> | null` (project id to score; `null` when the query has no word of two or more characters, meaning "no search")

Matching, per query word (after `stem`): an equal stem counts in full; otherwise, for words of three or more characters, a catalog word that starts with it counts 0.8; otherwise, for words of five or more characters that match nothing in the catalog by stem or prefix, a catalog word one edit away (insertion, deletion, substitution or swap of neighbours) counts 0.5. A project matches when every query word matches; its score sums, per query word, the best field weight times that factor.

- [ ] **Step 1: Write the failing tests** (small inline fixture projects, plus the real catalog read from `../../public/data/catalog.json`)

```js
test('word order does not matter', () => { assert.deepEqual(ids('imagery satellite'), ids('satellite imagery')) })
test('endings and prefixes match', () => {
  assert.ok(ids('satellites').includes('sat')); assert.ok(ids('imag').includes('sat'))
})
test('one typo is forgiven', () => { assert.ok(ids('satelite').includes('sat')) })
test('a real word is not bent into another', () => { assert.ok(!ids('solar').includes('polar-only')) })
test('accents and punctuation', () => {
  assert.ok(ids('Cote d Ivoire').includes('civ')); assert.ok(ids("Côte d'Ivoire").includes('civ'))
  assert.equal(searchProjects(index, 'a'), null); assert.equal(searchProjects(index, 'C++'), null)
})
test('a title match outranks a description match', () => {
  const s = searchProjects(index, 'mangrove'); assert.ok(s.get('title-hit') > s.get('desc-hit'))
})
test('finds everything the old substring search found', () => {
  for (const q of ['satellite', 'satellite imagery', 'Kenya', 'speech', 'Sentinel', 'CC-BY']) {
    const found = new Set(searchProjects(realIndex, q).keys())
    for (const p of realProjects.filter(p => substringMatch(p, q))) assert.ok(found.has(p.id), `${q}: ${p.id}`)
  }
})
```

`substringMatch` in the test is a copy of today's logic in `CatalogPage.jsx:210-231`.

- [ ] **Step 2: Run** `npm test`. Expected: FAIL, cannot find module `./search.js`
- [ ] **Step 3: Implement.** Keep a vocabulary (raw tokens and stems) in the index for the prefix and one-edit lookups.
- [ ] **Step 4: Run** `npm test`. Expected: PASS
- [ ] **Step 5: Commit** with message `Add a word search that ignores order and endings`

### Task 7: Use it on the catalog page; write the URL after a pause

**Files:**
- Modify: `src/pages/CatalogPage.jsx` (search block at 210-233, `handleFilterChange`, results-detail copy)

**Interfaces:**
- Consumes: `buildSearchIndex`, `searchProjects` (Task 6).
- Produces: `SEARCH_URL_DELAY_MS = 1000`.

- [ ] **Step 1: Filter and rank.** Build the index once per catalog (`useMemo`). With scores: keep only scored projects; sort by score, then `rankScore`. Without: today's `rankScore` order. The results line reads `sorted by best match` while a search is active.
- [ ] **Step 2: Debounce the URL.** Results update on every keystroke. When only `search` changed, write the URL `SEARCH_URL_DELAY_MS` after the last keystroke (a timer ref, reset on each keystroke, cleared on unmount, reading the latest filters from a ref). Any other filter change cancels the timer and writes at once.
- [ ] **Step 3: Check in the browser.** Wrap `history.replaceState` with a counter (Playwright `addInitScript`); type `satellite` into the search box one key at a time; after 1.5 s: counter is 1, URL has `?search=satellite`, results changed while typing. Browser back still restores the previous state.
- [ ] **Step 4: Verify and commit.** `npm test`, `npm run build` pass. Commit with rebuilt `docs/`, message `Search by words in any order; record a search once, not per keystroke`. Open PR 3.

---

## Part 4: Meaning search (branch `findability/meaning-search`)

### Task 8: Model files from a pinned source

**Files:**
- Create: `scripts/search_models.json`, `scripts/fetch_search_model.py`, `scripts/tests/test_fetch_search_model.py`, `src/search/config.json`
- Modify: `.gitignore` (add `public/models/` and `.cache/`), `package.json` (`"@huggingface/transformers": "4.3.2"`, exact)

**Interfaces:**
- Produces:
  - `scripts/search_models.json`: `{ "<model id>": { "revision": "<commit>", "pooling": "mean" | "cls", "queryPrefix": "<text>", "files": { "<path>": "<sha256>" } } }` with
    - `Xenova/all-MiniLM-L6-v2`: revision `751bff37182d3f1213fa05d7196b954e230abad9`, pooling `mean`, prefix empty
    - `Snowflake/snowflake-arctic-embed-xs`: revision `d8c86521100d3556476a063fc2342036d45c106f`, pooling `cls`, prefix `Represent this sentence for searching relevant passages: `
    - files for both: `config.json`, `tokenizer.json`, `tokenizer_config.json`, `onnx/model_quantized.onnx` (both Apache 2.0)
  - `src/search/config.json`: `{ "model": "<chosen id>", "pooling": "...", "queryPrefix": "...", "passageWords": 180, "relatedThreshold": <number>, "relatedLimit": 12 }` (filled in Task 10)
  - `fetch_model(model_id, dest_root) -> list[str]`; `copy_runtime(dest_root)`; CLI `python scripts/fetch_search_model.py [--all] [--dest DIR]` (default: the model in `src/search/config.json`, into `public/models`)

- [ ] **Step 1: Write the failing tests** (mock the HTTP call)

```python
def test_downloads_from_the_pinned_revision(self): ...  # requested URL contains '/resolve/751bff37...' and never '/main/'
def test_a_wrong_hash_raises_and_leaves_no_file(self): ...
def test_a_file_with_the_right_hash_is_not_downloaded_again(self): ...
```

- [ ] **Step 2: Run** `python -m unittest discover -s scripts/tests -t scripts -p 'test_fetch_search_model.py'`. Expected: FAIL (module missing)
- [ ] **Step 3: Implement.** Download `https://huggingface.co/<id>/resolve/<revision>/<file>`, verify sha256, write atomically. Fill the manifest hashes by downloading once at the pinned revision; cross-check each `.onnx` hash against `lfs.oid` from `https://huggingface.co/api/models/<id>/tree/<revision>/onnx`. `copy_runtime` copies the onnxruntime-web `.wasm` and `.mjs` files that transformers.js loads (confirm which in Task 11) from `node_modules/onnxruntime-web/dist/` to `<dest>/ort/`.
- [ ] **Step 4: Run all Python tests.** Expected: PASS
- [ ] **Step 5: Commit** with message `Fetch search models from a pinned, verified source`

### Task 9: Project vectors at build time

**Files:**
- Create: `src/search/vectors.js`, `src/search/vectors.test.js`, `scripts/build_search_vectors.mjs`
- Modify: `scripts/build.py` (after `generate_catalog_data.py`: run the fetch, then `node scripts/build_search_vectors.mjs`; both advisory: on failure print a warning and keep the previous vectors file)

**Interfaces:**
- Produces (`src/search/vectors.js`, pure, used by Node and browser):
  - `projectPassages(project, maxWords: number) -> string[]` (title, description, data characteristics, model characteristics, data types joined by `, `; empty fields skipped; whitespace words cut into chunks of `maxWords`)
  - `quantize(v: Float32Array) -> Int8Array` (`round(x * 127)`, clamped); `encode(Int8Array) -> string` and `decode(string) -> Int8Array` (base64)
  - `rankRelated(query: Float32Array, projects: Map<string, Int8Array[]>, { threshold, limit, exclude: Set<string>, allowed: Set<string> | null }) -> Array<{ id: string, score: number }>` (project score: best passage cosine, with int8 values divided by 127; kept when at least `threshold`, not excluded, allowed when a set is given; best first; at most `limit`)
- Produces (`scripts/build_search_vectors.mjs`): `embedProjects(projects, { modelId, root, pooling, queryPrefix, passageWords }) -> Promise<Map<string, Int8Array[]>>` (exported for Task 10); running the script writes `public/data/search_vectors.json`: `{ "model", "revision", "dims": 384, "projects": { "<id>": { "hash": "<sha256 of passages + model + revision>", "passages": ["<base64>"] } } }`, ids sorted, reusing a project's stored passages when its hash is unchanged.

- [ ] **Step 1: Write the failing tests**

```js
test('cuts long text into passages', () => {
  const p = { title: 'T', description: Array(399).fill('w').join(' '), data_types: [] }
  assert.deepEqual(projectPassages(p, 180).map(s => s.split(' ').length), [180, 180, 40])
})
test('quantised vectors survive the round trip', () => { /* decode(encode(quantize(v))) within 1/127 of v */ })
test('related keeps threshold, exclusions, filters and limit', () => {
  // four projects with known cosines 0.9, 0.7, 0.5, 0.3; threshold 0.4, exclude the 0.9 one, allowed omits the 0.5 one, limit 12
  assert.deepEqual(rankRelated(q, projects, opts).map(r => r.id), ['b'])
})
```

- [ ] **Step 2: Run** `npm test`. Expected: FAIL (module missing)
- [ ] **Step 3: Implement** both files. The Node script uses transformers.js with `env.allowRemoteModels = false` and `env.localModelPath` set to the fetched folder; pooling from the manifest, `normalize: true`.
- [ ] **Step 4: Verify.** `npm test` passes. Run `python scripts/fetch_search_model.py --all --dest .cache/search-models`, then the vectors script with either model, twice: the second run leaves `git diff --stat public/data/search_vectors.json` empty, and the file is under 300 KB.
- [ ] **Step 5: Commit** with message `Compute search vectors for every project at build time`

### Task 10: Answer key and evaluation (gate: Jonas picks the model and cut-off)

**Files:**
- Create: `scripts/search_eval/answer_key.json`, `scripts/search_eval/evaluate.mjs`
- Modify: `src/search/config.json` (after the gate)

**Interfaces:**
- Consumes: `buildSearchIndex`, `searchProjects` (Task 6); `embedProjects` (Task 9); `rankRelated` (Task 9).
- Produces: `answer_key.json`: `[{ "query": "satellite", "expect": ["ui_7", "..."] }]`.

- [ ] **Step 1: Draft the key** from the catalog: satellite (the approved list from Task 3), drone, speech, crop disease, mangroves, solar energy, weather, forest carbon, language/text, plus one country (Kenya) and one organization name taken from the catalog.
- [ ] **Step 2: Gate.** Jonas reviews the key; apply the corrections.
- [ ] **Step 3: Write `evaluate.mjs`.** For each model in the manifest (from `.cache/search-models`) and each threshold from 0.20 to 0.70 in steps of 0.05, print a Markdown table: share of expected projects found (direct plus related, averaged over queries) and the number of unexpected projects in "Related" (summed). Below it, per-query detail at each model's best threshold.
- [ ] **Step 4: Run** `node scripts/search_eval/evaluate.mjs`. Expected: the table for both models.
- [ ] **Step 5: Gate.** Jonas picks the model and threshold; write them, with that model's pooling and prefix, into `src/search/config.json`; run the fetch (chosen model only) and the vectors script.
- [ ] **Step 6: Commit** the key, the script, the config and `public/data/search_vectors.json` with message `Evaluate search models against a reviewed answer key`

### Task 11: Related projects in the browser

**Files:**
- Create: `src/search/worker.js`, `src/search/related.js`, `src/search/related.test.js`, `src/search/useRelatedProjects.js`
- Modify: `src/pages/CatalogPage.jsx` (below the grid), `src/styles/main.css`, `vite.config.js` (`worker: { format: 'es' }`), `scripts/utils.py:40` (`CSP`), `index.html:18`, `public/privacy/index.html` (head CSP, the Umami table, a new section)

**Interfaces:**
- Consumes: `src/search/config.json`; `decode`, `rankRelated` (Task 9); `withBasePath` (`src/utils/basePath.js`).
- Produces:
  - `shouldLoadModel({ connection, hasWasm, hasWorker }) -> boolean` and `acceptReply(replyId: number, latestId: number) -> boolean` in `related.js`
  - the worker protocol: in `{ type: 'embed', id: number, text: string, base: string }`; out `{ type: 'vector', id, vector: Float32Array }` or `{ type: 'error', id, message }`
  - `useRelatedProjects(query: string, { directIds: Set<string>, allowedIds: Set<string> }) -> { status: 'idle' | 'loading' | 'ready' | 'unavailable', related: string[] }`

- [ ] **Step 1: Write the failing tests**

```js
test('no model when data saving is on or the browser lacks WebAssembly', () => {
  assert.equal(shouldLoadModel({ connection: { saveData: true }, hasWasm: true, hasWorker: true }), false)
  assert.equal(shouldLoadModel({ connection: undefined, hasWasm: false, hasWorker: true }), false)
  assert.equal(shouldLoadModel({ connection: { saveData: false }, hasWasm: true, hasWorker: true }), true)
})
test('a reply to an older query is dropped', () => {
  assert.equal(acceptReply(3, 4), false); assert.equal(acceptReply(4, 4), true)
})
```

- [ ] **Step 2: Run** `npm test`. Expected: FAIL (module missing)
- [ ] **Step 3: Implement.**
  - The worker imports transformers.js dynamically on its first message and sets `allowRemoteModels = false`, `localModelPath = base + 'models/'`, `useBrowserCache = false`, `backends.onnx.wasm.wasmPaths = base + 'models/ort/'` and `numThreads = 1`. It embeds `queryPrefix + text` with the configured pooling and `normalize: true`.
  - The hook does nothing until the query is non-empty and `shouldLoadModel` allows it. On the first use it starts the worker and fetches `data/search_vectors.json` once. It debounces queries by 250 ms, tags each with an increasing id and drops stale replies. Any failure sets `unavailable` with no related projects, and it never throws.
  - `CatalogPage` renders, under the grid while a search is active and related projects exist, a `section` with heading `Related`, the note `Close in meaning, without your exact words.`, and the same cards in a grid. While loading it shows one `aria-live` line, `Looking for related projects…`. Counts stay direct-only.
  - CSP: add `'wasm-unsafe-eval'` to `script-src` in `scripts/utils.py`, `index.html` and `public/privacy/index.html`.
  - Privacy page: add a row to the Umami table, `Search terms` / `What people look for, so the catalog's tags can follow`. After "Other services", add a section `Search`: `The first search downloads a search model of about N MB from this site. Your browser keeps it in its normal cache, like the site's other files, and the matching runs on your device.` N is measured in Task 12.
- [ ] **Step 4: Check in the browser** (`npm run dev`, Playwright).
  - Searching `satellite` shows a Related group with no project from the direct list.
  - Every `models/` request goes to localhost.
  - Note which `ort-*.wasm` file is requested and make sure `copy_runtime` copies exactly it.
  - With `navigator.connection.saveData = true` (init script) there is no `models/` request.
  - With `public/models` renamed there is no error on screen and no Related group.
- [ ] **Step 5: Verify and commit.** `npm test`, `npm run build`, `python scripts/check_head_parity.py` pass. Commit with rebuilt `docs/` (including `docs/models/`), message `Show projects related by meaning under the direct matches`

### Task 12: Size, try-out, notes

**Files:**
- Modify: `public/privacy/index.html` (the number N), `CLAUDE.md` (local file: a short "Search" section)

- [ ] **Step 1: Measure.** `npm run build && npm run preview`. In Playwright, sum the bytes of the `models/` requests on a first search; round to whole MB; put that number into the privacy line; rebuild.
- [ ] **Step 2: Gate.** Jonas tries the preview with real queries. Fix what comes up before merging.
- [ ] **Step 3: Write the CLAUDE.md section:** `src/search/config.json` picks the model and cut-off; `scripts/fetch_search_model.py` fetches pinned files (`public/models/` is gitignored, `docs/models/` is committed); `scripts/build_search_vectors.mjs` runs in `build.py`; the CSP carries `'wasm-unsafe-eval'` for the in-browser model; `scripts/search_eval/` re-scores a model change.
- [ ] **Step 4: Commit and open PR 4** with message `Note the search size on the privacy page`.
- [ ] **Step 5: After merge,** check the live compression: `curl -s -o /dev/null -w '%{size_download}\n' -H 'Accept-Encoding: gzip, br' https://fair-forward.github.io/datasets/models/ort/<file>.wasm`. Tell Jonas the real first-search size; if it differs from the privacy line by more than 2 MB, correct the line.
