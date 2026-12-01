---
target: the catalog page
total_score: 31
p0_count: 0
p1_count: 2
timestamp: 2026-07-13T15-17-33Z
slug: src-pages-catalogpage-jsx
---
Method: dual-agent (A: a35f911f7a7a8ef1d · B: a389b756c1943b196)

# Critique: Catalog page (`src/pages/CatalogPage.jsx`)

Register: product (data-catalog tool with an expressive showcase hero). Reviewed against PRODUCT.md, DESIGN.md ("The Open Greenhouse"), the five surface components, and five live-page screenshots (desktop hero/grid, detail panel, mobile hero/filters). Branch: redesign/clean-emerald.

## Design Health Score

| # | Heuristic | Score | Key issue |
|---|-----------|-------|-----------|
| 1 | Visibility of system status | 3/4 | aria-live counts, animated counters, "Copied!", health status; but no summary of which filters are applied. |
| 2 | Match system / real world | 2/4 | "Access Model/System 4" is system-speak; use-case links sit under a "MODELS" heading (factual mislabel). |
| 3 | User control & freedom | 4/4 | Esc, overlay-click, Back, global Clear, full URL state (shareable + back/forward). Excellent. |
| 4 | Consistency & standards | 2/4 | Two chip styles for one access action; label casing inconsistent; panel contradicts the doc's own No-Eyebrow + no-side-stripe rules. |
| 5 | Error prevention | 4/4 | Filters can't reach invalid states; stale bookmarks guarded; empty state handled. |
| 6 | Recognition over recall | 3/4 | Values persist and the depth legend explains dots, but five collapsed "any" dropdowns force opening each; no active-filter chips. |
| 7 | Flexibility & efficiency | 3/4 | Strong URL/keyboard/shareable plumbing + click-to-filter SDG badge, but single-select filters and one fixed sort. |
| 8 | Aesthetic & minimalist | 3/4 | Hero/grid airy and disciplined; the panel's Data-Characteristics wall and crammed rail undercut it. |
| 9 | Error recovery | 4/4 | Catalog error state with retry + GitHub link; empty state with guidance; "links down" health warning. |
| 10 | Help & documentation | 3/4 | Depth legend present, but the maturity stepper and "documentation depth" scoring are never explained. |
| **Total** | | **31/40** | **Good — friction concentrated in the detail panel and filter row.** |

## Anti-Patterns Verdict

**LLM assessment (split):** The card grid and hero read as genuinely considered — real project photography, SDG badges, and per-card documentation-depth dots give a uniform grid real information, so it reads as a well-labelled specimen shelf, not a cookie-cutter card wall. The hero stays "impressive without selling": near-black display title (no gradient), an inline stats strip with hairline dividers instead of a big-number tile grid. BUT the signature detail panel is the least on-brand surface and directly contradicts the design system the project wrote for itself: every label is an uppercase letter-spaced eyebrow (INDIA at 0.22em, CONTACT / AUTHORS, DATA CHARACTERISTICS, DATASETS, MODELS, MATURITY), and the contact callout carries a 3px emerald left-stripe. Both are explicit DESIGN.md Don'ts.

**Deterministic scan (detect.mjs, exit 2):** The catalog SPA shell (docs/index.html, shares the compiled CSS) is essentially clean — 1 finding, `single-font`, which is a false positive (DESIGN.md's One Voice Rule is deliberate). The 25 project-page findings (Public Sans, JetBrains Mono, off-system colors/sizes) come from the prerendered SEO pages (scripts/generate_seo_pages.py) that still ship the OLD design system — real drift, but a different template, not the catalog. CSS grep confirmed: no gradient text; one real side-stripe (main.css:2362); backdrop-filter only on the sanctioned SDG badge + modal scrims; !important only in the reduced-motion block; z-index 9999/999 off-scale but conventional.

**Contrast (exact WCAG):** --text-faint #9aa2ac = 2.58:1 on white / 2.40:1 on canvas — FAIL at every size. Used on the search placeholder, "89 of 89 results" count, the documentation-depth legend, and card license text. --primary #0d8a5f on white = 4.36:1 — FAILS normal-text AA (4.5), passes large only; affects "View details ->", "Explore insights", and white-on-emerald button labels rendered under ~18px.

**Visual overlay:** none injected (Claude browser extension not connected; used Playwright screenshots as shared evidence instead). No live overlay is available in a browser tab.

## Overall Impression

A credible, genuinely on-brand browse experience wrapped around a detail panel that breaks its own rules at the exact moment it matters most. The catalog does the hard part well — scan-to-find is fast, honest, and distinct. The single biggest opportunity is the detail panel: it is where "the asset is the destination" is supposed to pay off, and today it is the page's weakest, most templated surface (ordinal link labels, raw-URL walls, eyebrow labels, a banned side-stripe).

## What's Working

1. **A funder-facing hero that refuses to become a SaaS pitch.** Near-black display title, inline stats strip with hairline dividers (not a metric-tile grid), recessed emerald-focus search well. It signals breadth to policymakers without the big-number template DESIGN.md bans. The restraint is the achievement.
2. **Documentation-depth dots as an honest trust primitive.** A 5-dot completeness meter on every card and rail, with a plain-language legend, turns "verified before visible" into a scannable signal and gives the uniform grid genuine per-card information.
3. **State-in-URL plus real accessibility plumbing.** Every filter/search/open-project lives in the query string (shareable, back/forward-safe, guarded against stale bookmarks); the panel has a focus trap, Esc/overlay close, focus restore, aria-live counts, and reduced-motion support. Most catalogs ship none of this.

## Priority Issues

### [P1] The signature detail panel violates the project's own DESIGN.md
Every label is an uppercase tracked eyebrow (`.panel-eyebrow` 0.22em, `.panel-freetext-label`/`.rail-cluster-label` 0.14em, `.panel-contact-top-label`), and `.panel-contact-callout` (main.css:2362) carries `border-left: 3px solid var(--primary)` on top of a full border. Both are explicit Don'ts in the DESIGN.md just written (No-Eyebrow Rule; "no border-left colored stripe"). This is the strongest "AI made this" tell on the surface and a self-contradiction.
- Why it matters: The signature component undermines the stated system; it is exactly the "generic generated-page look" PRODUCT.md rejects.
- Fix: Convert panel labels to sentence case, drop `text-transform: uppercase` and 0.1-0.22em tracking, carry hierarchy with weight (600) + size. Replace the contact-callout side-stripe with a full 1px border, a background tint, or a leading icon.
- Suggested command: /impeccable polish (with /impeccable typeset for the labels)

### [P1] "The asset is the destination" collapses at the moment of commitment
The rail CTAs read `Access Dataset`, `Access Dataset 2`, `Access Dataset 3`, `Access Model/System 4` (DetailPanel.jsx:524,549) — ordinals that name nothing; use-case links render under a "MODELS" heading (DetailPanel.jsx:544), a factual mislabel; and Data/Model Characteristics render as a dense bulleted wall with raw `https://huggingface.co/...` URLs inline. At the instant the user commits to an outbound asset, the labels are the least informative element on the page.
- Why it matters: Directly breaks the top design principle and the primary user's (practitioner) core job; also PRODUCT.md's "dense bureaucratic data portal" anti-reference.
- Fix: Label each link by real destination (host + name derived from the URL when link.name is absent: "Hugging Face - spiredatasets", "GitHub repository"); rename the "Models" cluster to what usecase_links actually are; parse the bulleted characteristics into a real list and shorten inline URLs to link text. Unify `.rail-chip` and `.rail-chip-sm` into one chip.
- Suggested command: /impeccable clarify

### [P2] Contrast fails the house 4.5:1 bar on load-bearing text
--text-faint #9aa2ac (2.40-2.58:1) is used on the search placeholder, "89 of 89 results" count, the depth legend, and card license text; --primary emerald small text ("View details ->", "Explore insights", white-on-emerald button labels) sits at 4.36:1, just under AA for normal text.
- Why it matters: PRODUCT.md sets 4.5:1 as a house standard; the primary result-count status line is nearly invisible, and the main action color fails at CTA sizes.
- Fix: Move results-count/legend/license/placeholder to --text-muted (#5f6873, ~5.3-5.6:1) or darker; reserve --text-faint for decoration only. Add a slightly darker emerald token for small text/labels on white (or render emerald CTAs at large/bold), keeping the brand hue.
- Suggested command: /impeccable harden (then /impeccable audit to confirm)

### [P2] The filter row overloads the decision point
Segmented control (3 segments) + 5 "any" dropdowns + Clear is ~7 simultaneous choices in cryptic lowercase, with no cue where to start, single-select only, and one fixed sort. Fails cognitive-load chunking and minimal-choices.
- Why it matters: The primary practitioner has no starting cue and no way to see what is applied; funders bounce off complexity.
- Fix: Keep the segmented control + search + one or two primary filters (Country, SDG) visible; collapse Type/Maturity/Status behind a "More filters" disclosure; surface an active-filter chip summary above the grid so applied filters are recognizable, not recalled.
- Suggested command: /impeccable distill (with /impeccable layout for the bar)

### [P2] Keyboard operability gap on the primary browse action
The card is a `<div onClick>` (ProjectCard.jsx:58) with no role/tabindex/key handler, and "View details ->" is a plain `<span>` (ProjectCard.jsx:142). Only the inner title link is focusable, so a keyboard/screen-reader user gets a smaller, inconsistent hit target than a mouse user for the core action.
- Why it matters: Undercuts the panel's otherwise strong a11y and the house accessibility bar; persona Sam can't operate the visible CTA.
- Fix: Make the card a real button/link (role="button", tabIndex 0, Enter/Space handler, or wrap in an anchor to the project URL) and make "View details" a focusable control, keeping one primary activation path.
- Suggested command: /impeccable harden

## Persona Red Flags

**Alex (power user):** single-select filters only (no multi-country/type); no user sort (documentation depth is hard-fixed); no dense/list view for 89 image cards; ordinal access labels force opening each link to learn its target.

**Sam (accessibility-dependent):** card is a non-interactive div, visible "View details" CTA is a non-focusable span; faint placeholder/results-count/legend/license fail 4.5:1. Positive: panel focus trap, Esc, focus restore, and filter aria-labels are genuinely good.

**Practitioner / developer (primary audience):** reusability facts (format, size, language coverage) are buried in the bulleted characteristics wall instead of discrete fields; "Access Dataset 2/3" hide host/format; the "MODELS" cluster actually holds use-case/system links, which can mislead someone hunting a model.

**Funder / policymaker (secondary):** the one path to the breadth story — "Explore insights & visualizations" — is small and right-aligned; no at-a-glance geographic coverage on the catalog; the gold-ember provenance ("Catalyzed by", financiers) is buried per-project and never summarized at the landscape level.

## Minor Observations

- Warm fade over a cool canvas: card image bottom-fade uses rgba(251,250,246,...) warm cream (main.css:691) while the card is pure white and the canvas is cool #f6f7f7 — a subtle break of "Don't warm the canvas."
- Dead purple-bordered `.data-type-chip` (main.css:759, border: 1px solid var(--color-purple)) is legacy and unused; prune it before it breaks the One Living Color Rule.
- `.card h3` and `.stat-strip-value` reference var(--font-serif); harmless today (aliases to sans) but invites a future serif regression.
- Prerendered SEO project pages (docs/projects/*/index.html) still ship the OLD Public Sans / JetBrains Mono system; they are out of scope for this page but are real design drift worth a separate sync.
- First card imagery (neck / red-nails close-up) drifts toward decorative stock among otherwise project-authentic photos.

## Questions to Consider

1. If "the asset is the destination," why is the outbound link ("Access Dataset 2") the least informative element on the panel, at the precise moment of commitment?
2. The DESIGN.md bans uppercase tracked eyebrows and side-stripes as Named Rules, yet the signature panel uses both. Which is the source of truth — the written system or the shipped panel?
3. Should a scan-to-reuse catalog default to a photo-grid at all, or also offer a dense list/table view for practitioners who already know what they want?
4. The stats strip rents prime hero real estate to funder-facing counts. Does the practitioner — the person who "must leave satisfied" — benefit, or is the top of their task surface given to the secondary audience?
5. Is a single fixed sort ("documentation depth") an honest editorial stance, or does it quietly bury freshly-added, thinly-documented but valuable assets below the fold?
