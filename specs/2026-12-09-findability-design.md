# Findability: data-type tags, multi-choice filters, word and meaning search

Date: 2026-12-09. Status: reviewed; open questions answered by Jonas.

## Why

People come to the catalog with a theme in mind. The PR team asked "what did we do with satellite
imagery?"; developer communities look for building blocks on a topic; other donors want to see what
was funded in an area. Today that question has no reliable answer:

- The type tag "Geospatial/Remote Sensing" (37 projects) mixes satellite work with drone, ground-sensor
  and field-mapped data, and 3 satellite projects are not tagged geospatial at all (one, "Crop Type
  Identification from Satellite Imagery", is tagged only Tabular). "Meterological" is misspelled.
- Every filter takes one value.
- Search is a substring match on the exact phrase: "satellite" finds 29, "satellite imagery" 19,
  "imagery satellite" 0, and projects that only say "Sentinel" are missed.

Success: someone looking for satellite work finds all of it (about 32 projects), through a tag they can
click or a word they type, and nothing is presented as a direct match that is not one. The same holds
for any other theme, including ones nobody has tagged.

## Goals

1. Data-type tags say what the data is, with satellite and drone imagery explicit.
2. Type, SDG and country filters accept several values at once.
3. Search finds projects regardless of word order, word endings and small typos, and also by meaning
   ("satellite" finds a project that only says "Sentinel-2").
4. The search is measured against a reviewed answer key; that measurement picks the model and the
   cut-off.

## Non-goals

- Re-tagging the other types (Images, Tabular, Text, Voice, Other).
- Queries in languages other than English (the catalog text is English).
- Result counts inside the dropdowns.
- Search on the Insights page.
- A note about the tag rename in the API guide: the API has no known consumers yet and the new values
  are correct (decided by Jonas).

## Anti-goals (failure even if it works)

- The page loads slower for a visitor who never searches.
- The new search sends anything to a third party (model and runtime come from our own origin), or
  anything has to be paid for. The one exception is decided: the finished search term stays in the
  page address and is recorded by the existing analytics, once per search (Jonas: useful to learn what
  people look for); the privacy page says so.
- A loosely related project is shown as if it were a direct match.
- A project carries a tag its own description does not support (PRODUCT.md: verified before visible).
- A hand-maintained list of related terms (considered and rejected: it has to grow with every new
  project).

## Constraints

- Static site on GitHub Pages; no server. `docs/` is the committed build output.
- Six page heads share one CSP; `scripts/check_head_parity.py` fails the build on drift (CLAUDE.md).
- Non-technical team members rebuild through GitHub Actions (`update_from_google_sheets.yml`, which
  already sets up Python and Node). No new secrets.
- The master Google Sheet is the source of truth; writes to it fail closed and skip protected cells
  (CLAUDE.md, "Sheet corrections").
- Visual language: DESIGN.md ("Open Press") and `src/styles/tokens.css`.
- Generated files must be byte-identical when re-run without data changes.
- Tests: `npm test` (node's runner) for JS, `python -m unittest discover -s scripts/tests -t scripts`
  for Python.

## Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| A. Fix the tags in the Sheet, multi-choice filters | Precise and reviewed, gives a shareable link; only covers tagged themes | Chosen |
| B. Better word search (word order, endings, typos) | Covers every theme, no new data; misses synonyms | Chosen |
| B'. Word search plus a hand-written related-terms list | Catches synonyms; the list must grow with the catalog | Rejected by Jonas: does not scale |
| C. Meaning search with a free model in the visitor's browser, self-hosted | Scales with no upkeep, no cost, no third party; about 26 MB on first search | Chosen (replaces B') |
| C'. Meaning search through a hosted model service | No download for visitors; costs money, a running service, queries leave the site | Rejected |
| Multilingual model | Handles non-English queries; 118 MB and up | Rejected |
| Split "Geospatial/Remote Sensing" into "Satellite" and "Geospatial (other)" | Mutually exclusive tags; confusing, since satellite imagery is geospatial | Rejected; replaced by a parent tag plus specific tags |

## Part 1: Tags

### The rule

- **Geospatial**: the data is tied to places on a map.
- **Satellite Imagery** / **Drone Imagery**: the project used pictures from this source, in its
  data, its model or its tool. The published files need not contain the pictures (decided by Jonas:
  the question people bring is "what did we do with satellite imagery?"). A passing mention, such as
  satellites named as a future idea, does not count.
- Satellite Imagery always comes with Geospatial (satellite pictures are always located). Drone Imagery
  comes with Geospatial only when the project's text says the pictures are tied to locations (drone
  close-ups of individual trees, as in ui_12, are not).

"Geospatial/Remote Sensing" is renamed **Geospatial** (the remote-sensing part is now said by the
imagery tags). Vocabulary after the change: Drone Imagery, Geospatial, Images, Meteorological, Other,
Satellite Imagery, Tabular, Text, Voice.

### The changes (Sheet, Data Type column)

| Projects | Today | After |
|---|---|---|
| 28 geospatial projects that mention satellites or Sentinel (Appendix A) | Geospatial/Remote Sensing (+ others) | Satellite Imagery, Geospatial (+ the same others) |
| ui_75 Crop Type Western Cape, ui_6 Côte d'Ivoire biomass, ui_9 Ecuador electricity | Tabular / Images / Meterological | Satellite Imagery, Geospatial added to their own tags |
| ui_64 Tomato Stress, ui_71 Agro-thermography, ui_45 Miti360 | Geospatial/Remote Sensing, Images (+ Tabular) | Drone Imagery, Geospatial, Images (+ Tabular) |
| ui_67 Maize Stress, ui_68 Weeties | Geospatial/Remote Sensing, Images, Drone Imagery | Drone Imagery, Geospatial, Images |
| ui_16 Cocoa Ghana | Geospatial/Remote Sensing | Satellite Imagery, Geospatial (its field data exists to improve satellite land-use maps) |
| ui_0 African Trees, ui_23 India air quality, ui_21 Imarika | Geospatial/Remote Sensing (+ others) | Geospatial (+ the same others) |
| ui_1 BenMangroves | Drone Imagery, Tabular, Other | Geospatial added (its pictures are located) |
| ui_12 Cashew Ghana | Drone Imagery | unchanged (pictures not described as located) |
| ui_19 drone crop-yield dataset, ui_52 solar adoption Madagascar | ui_19: Images; ui_52: Geospatial/Remote Sensing | check for Drone Imagery (their text describes drone/UAV pictures) |
| ui_9, ui_21, ui_38, ui_55, ui_80 | Meterological | Meteorological |

Every Satellite Imagery or Drone Imagery addition is checked against the project's own text before it
goes on the list: did the project use the pictures, in its data, model or tool? The scan behind
Appendix A matched the words "satellite" or "Sentinel" anywhere, so some may be passing mentions.
(The Indonesian disinformation project mentions satellites only as a future idea; it is not on the
list.) Under the rule, projects whose published files are derived from imagery count: ui_80 (tables
from satellite products), ui_9 (its app uses satellite images), ui_4 (labels for imagery), ui_2,
ui_79. Read ui_40 and ui_52 closely. Expected total: about 32.

### Applying it

A one-off script (not committed) reads the Sheet, prints every Data Type cell it would change as
before/after, and writes nothing until Jonas approves that list. It then writes only Data Type cells,
refuses to run if the header does not match exactly, and skips protected cells and formulas, as
`sheet_corrections.py` does. The dry run lists every cell it cannot write (the protected range may
include ui_0's row); Jonas edits those by hand. Part 1 is done only when no cell still reads
"Geospatial/Remote Sensing" or "Meterological". After the write, the normal sheet sync rebuilds the
catalog.

Jonas updates the Data Type guidance in the Sheet's explanation row by hand (the row is protected), so
editors see the rule.

### Keeping it right

`validate_data.py` gains a `KNOWN_DATA_TYPES` list (same pattern as `KNOWN_LICENSE_VALUES`) and adds an
`[Auto-check]` note on the Data Type cell when a value is not in the list (catches the next
"Meterological") or when Satellite Imagery appears without Geospatial. Drone Imagery is not checked
(see the rule). A cell the validator cannot annotate because it is protected is reported in the
console output instead.

### Code that names tags

- `scripts/download_placeholder_images.py`: update the keyword map to the new names.
- `scripts/generate_api.py` line 169: the example "Such as Voice or Geospatial/Remote Sensing" becomes
  "Such as Voice or Satellite Imagery".
- `ProjectCard.jsx` shows the first tag plus a count; it shows an imagery tag ahead of Geospatial, so a
  card reads "Satellite Imagery +1", not "Geospatial +1" (display only; the data order is unchanged).

## Part 2: Multi-choice filters

- Type, SDG and country become dropdowns with checkboxes (one shared component). Maturity and status
  stay single-choice.
- Type moves out of "More filters" into the main row next to SDG and country; the drawer keeps maturity
  and status.
- Within one filter the choices combine with OR ("Kenya or Uganda"); across filters with AND.
- The type list shows the family:

  ```
  [ ] Geospatial
        [ ] Satellite Imagery
        [ ] Drone Imagery
  [ ] Images
  ...
  ```

  The indent is display only: every option matches its own tag exactly, so ticking Geospatial matches
  projects tagged Geospatial (every satellite project, and the located drone projects). No expansion
  logic.
- URLs use repeated parameters (`?country=Kenya&country=Uganda`), so values containing commas are safe.
  Existing single-value links keep working, including `?region=` and the links from the Insights page
  (`/?sdg=...`, `/?region=...&sdg=...`).
- Each selected value shows as its own removable chip; "Clear" clears all.
- Accessible: the trigger is a button with `aria-expanded`; options are labelled checkboxes reachable by
  keyboard; Escape closes and returns focus to the trigger; clicking outside closes; usable by touch
  and on narrow screens.
- Styled per DESIGN.md: square corners, hairline borders, no shadow at rest, emerald reserved for
  action.

## Part 3: Search

### 3a. Word search

A new `src/utils/search.js` (pure functions, unit-tested) replaces the inline substring filter in
`CatalogPage.jsx`.

- Normalise text and query: lowercase, strip accents, split on anything that is not a letter or digit.
- Light stemming on both sides (plural -s/-es/-ies, -ing, -ed) so "satellites" finds "satellite".
- Every query word must match somewhere in the project, in any order. A word matches a catalog word
  that is equal after stemming, starts with it (query words of 3 or more letters, so "imag" finds
  image, images, imagery), or is one edit away (words of 5 or more letters, so "satelite" works).
- Searches the same fields as today, so no current match is lost: title, description, organizations,
  contact, authors, data and model characteristics, how to use, licence, access note, countries, SDGs,
  data types.
- Ranking: a match in the title or tags counts most, description next, characteristics and how-to-use
  after, organizations, contact, licence and access note least. Ties fall back to `rankScore`.
- The index is built once when the catalog loads.
- The URL's `?search=` is updated only after typing pauses (about one second) instead of on every
  keystroke. Today each keystroke rewrites the URL, and the analytics tracker counts each rewrite as a
  pageview ("s", "sa", "sat", ...), which inflates the counts. Results still update as you type.
- Tests cover word order, word endings, a typo, the phrases today's search misses, and exact queries
  that must still work (an organization name, a country).

### 3b. Meaning search

**Model.** Two English candidates of the same size, both int8 ONNX, about 23 MB:
`Xenova/all-MiniLM-L6-v2` (most widely used) and `Snowflake/snowflake-arctic-embed-xs` (trained for
search). The evaluation (3c) picks one. Licences must be checked to allow redistribution before
either is shipped.

**Runtime.** `@huggingface/transformers`, loaded by dynamic import inside a same-origin module Web
Worker, so the page's own bundle does not grow and the main thread never blocks. Nothing loads until
the visitor types in the search box. When the browser signals Save-Data, the model is not downloaded.

**Storage on the device.** Model and runtime are kept only in the browser's ordinary HTTP cache,
like every other file the site serves; the library's own Cache API storage is switched off. The
privacy page gets two plain lines: the first search downloads a search model from this site, and the
analytics records search terms.

**Self-hosted.** The model files and the ONNX runtime `.wasm` are served from our own origin under
`models/`; remote model loading is switched off. At runtime nothing is requested from Hugging Face,
jsDelivr or any other host. GitHub Pages cannot send cross-origin isolation headers, so the runtime
runs single-threaded; that is fast enough for one short query.

**One copy in git.** A fetch script downloads the model from a pinned Hugging Face revision and checks
its hash into a gitignored source folder; the build copies it into `docs/models/`, which is committed.
CI runs the same fetch. Each model version adds about 23 MB to the repository once.

**Project vectors at build time.** A Node script (run by `scripts/build.py` after
`generate_catalog_data.py`) uses the same library and model to turn each project into vectors and
writes `public/data/search_vectors.json`, recording the model name and revision. Text per project:
title, description, data and model characteristics, data types. Long text is split into passages that
fit the model's input limit; a project's score is its best passage. Values are quantised, and a
project is only re-computed when its text changes, so an unchanged catalog gives a byte-identical file.
New projects get vectors at the next build with no manual step.

**Query.** The worker turns the query into a vector (with the query prefix the model expects, if any)
and compares it with every passage.

**Display.**
- Direct matches (word search) show first, as the grid does today.
- Below them, a labelled group of related projects: meaning matches above the cut-off that are not
  already direct matches, within the active filters, best first. The label follows the plain-copy rule
  (short, no "we").
- Header counts and stats describe direct matches only.
- While the model loads, direct matches show at once; the related group appears when ready, with at
  most one quiet status line.
- If the model cannot load (old browser, Save-Data, error), the related group is simply absent.

**CSP.** Add `'wasm-unsafe-eval'` to `script-src` in all six heads (`CSP` in `scripts/utils.py`, plus
the literal copies in `index.html` and `public/privacy/index.html`); `check_head_parity.py` must pass.
`connect-src 'self'` already covers fetching our own model; the worker is same-origin.

**Size.** On a visitor's first search: about 23 MB of model plus the runtime `.wasm` (2.7 MB if GitHub
Pages compresses `.wasm`, 14 MB if it does not; verify on the live site and report the real figure).
Later visits use the browser cache.

### 3c. Evaluation

- An answer key of about ten real queries, each with the project IDs it should find, drafted from the
  catalog and reviewed by Jonas before it is used. Topics: satellite, drone, speech/voice, crop disease,
  mangroves, solar energy, weather, forest carbon, language/text, plus two exact-name queries (a
  country, an organization). The satellite query's key is the checked list from Part 1.
- A Node script runs both models over the key at a range of cut-offs and reports, per model and
  cut-off: expected projects found (direct plus related), and unexpected projects in the related group.
- Jonas picks the model and cut-off from that report; the cut-off is stored in one config value.
- Before merge, Jonas tries it in a local preview with real queries.

## Order of work

1. Tags in the Sheet, plus the validator check. Ships value on its own: the satellite filter works.
2. Multi-choice filters.
3. Word search.
4. Meaning search and evaluation.

Separate pull requests, so 1 to 3 go live without waiting for the model work.

## Left to the builder

Exact stemming rules, typo algorithm and field weights; the filter component's structure and markup
within DESIGN.md; the wording of the related-group label and status line; vector quantisation and
passage size; the names and locations of the new scripts and the answer-key file.

## Calls made in this design (for Jonas to check)

- Type moves from "More filters" into the main filter row.
- Cards show the imagery tag ahead of Geospatial.
- Header counts reflect direct matches only, not the related group.
- No model download when the browser signals Save-Data.
- Satellite Imagery always implies Geospatial; Drone Imagery only when the pictures are located.
- The model is kept in the ordinary browser cache only; the privacy page mentions it.
- The search URL updates after typing pauses, ending one-pageview-per-keystroke in analytics.
- The Sheet edit runs as a one-off script with a reviewed dry run, not as hand edits.
- This document lives in `specs/` because `docs/` is the public website.

## Appendix A: geospatial projects that mention satellites or Sentinel

Each needs the check described in Part 1 before it gets Satellite Imagery.

ui_7 Mangrove Carbon Credits; ui_34 forest degradation and restoration; ui_66 AIM (Sentinel only);
ui_69 Chlorophyll-Busters (Sentinel only); ui_46 Agrof4resilience; ui_4 transportation impact
Colombia; ui_72 Discovering Agriculture Insurance (Sentinel only); ui_40 Early Warning System;
ui_80 Solar Irradiance; ui_79 green energy grids Uganda; ui_84 Forest Carbon Stock Senegal;
ui_31 Forest Forward II; ui_63 From Maps to Meals; ui_52 solar adoption Madagascar; ui_36 High Carbon
Stock Approach; ui_11 Indigenous Knowledge Meets AI; ui_39 oil palm Indonesia; ui_82 deforestation and
land use; ui_10 palm oil, shrimp and mining Ecuador; ui_32 Open Soil Data; ui_18 PheDEF; ui_2 Powering
Rural Futures; ui_29 Predicting Crop Health; ui_5 Colombian mangroves; ui_73 SAR Busters;
ui_60 Solutions from space Rwanda; ui_70 The Agro-Innovators; ui_65 Internet of Crops.
