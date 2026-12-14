import json
import os
import re
import argparse
from datetime import datetime
from utils import (KNOWN_COUNTRIES, KNOWN_DATA_TYPES, DEFAULT_CREDENTIALS_PATH, get_gsheet_client, check_urls,
                   project_rows)
from generate_catalog_data import KNOWN_LICENSE_VALUES
from sheet_notes import merge_note
from sheet_protection import is_protected, read_protected

parser = argparse.ArgumentParser(description='Validate catalog data and generate quality report.')
parser.add_argument('--input', type=str, default="public/data/catalog.json", help='Path to catalog JSON')
parser.add_argument('--output', type=str, default="docs/data_quality_report.md", help='Path to output report')
parser.add_argument('--check-urls', action='store_true', help='Validate that all HTTP URLs resolve (makes network requests)')
parser.add_argument('--write-notes', action='store_true', help='Write quality notes to Google Sheet cells')
parser.add_argument('--credentials', type=str, default=DEFAULT_CREDENTIALS_PATH,
                    help='Path to Google Sheets credentials (only used with --write-notes)')
parser.add_argument('--excel', type=str, default="docs/data_catalog.xlsx",
                    help='Path to Excel file (for row mapping with --write-notes)')
args = parser.parse_args()

# Column names in the Google Sheet / Excel
COL_LICENSE = 'License'
COL_ORGS = 'Organizations Involved'
COL_DESCRIPTION = 'Description - What can be done with this? What is this about?'
COL_DATA_CHARS = 'Data - Key Characteristics'
COL_HOW_TO_USE = 'Deep Dive - How can you concretely work with this and build on this?'
COL_MODEL_CHARS = 'Model/Use-Case - Key Characteristics'
COL_DATASET_LINK = 'Dataset Link'
COL_USECASE_LINKS = 'Model/Use-Case Links'
COL_DATA_TYPE = 'Data Type'

# Aliases for each canonical column name (matching CANONICAL_COLUMN_MAP in build_and_sync.py).
# The Google Sheet may use any of these as the actual header.
COLUMN_ALIASES = {
    COL_LICENSE: ["License", "Usage Rights"],
    COL_ORGS: [
        "Organizations involved - including logos, links and visual elements",
        "Organizations Involved", "Contributing Organizations", "Partners"
    ],
    COL_DESCRIPTION: [
        "Description - What can be done with this? What is this about?",
        "Description - What can be done", "Description", "About",
        "What this is about and how can I use this? ",
        "What this is about/Description"
    ],
    COL_DATA_CHARS: [
        "Data - Key Characteristics", "Data Characteristics", "Data Details",
        "Data: how to use it & key characteristics ",
        "Data characteristics: how to use it & key characteristics  & Responsible AI Assessments"
    ],
    COL_HOW_TO_USE: [
        "Deep Dive - How can you concretely work with this and build on this?",
        "Deep Dive - How can you concretely work", "Deep Dive", "How to Use",
        "Deep dive: How can you concretely work with this and built on this? How much will this cost and which resources are available to help me? ",
        "How to use it: How can you concretely work with this and built on this? How much will this cost and which resources are available to help me?",
    ],
    COL_MODEL_CHARS: [
        "Model/Use-Case - Key Characteristics", "Model Characteristics",
        "Model Details", "Use Case Characteristics",
        "How to use & key characteristics of the AI Model, Software, AI Application",
        "Model characteristics: How to use & key characteristics of the AI Model, Software, AI Application (if applicable)",
    ],
    COL_DATASET_LINK: ["Dataset Link", "Dataset URL", "Access to the dataset [link]"],
    COL_USECASE_LINKS: [
        "Model/Use-Case Links", "Use Case Link", "Model Link", "Model/Use Case URL",
        "Access to AI Model, Software, AI Application [link]",
        "Access to AI Model /Software / AI System [link]",
    ],
    COL_DATA_TYPE: ["Data Type", "Type", "Type of Data"],
}


def validate_catalog(catalog_path):
    """Run all validation checks and return structured issues."""
    with open(catalog_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    projects = data.get('projects', [])
    issues = {
        'low_score': [],
        'license': [],
        'org_person_names': [],
        'country': [],
        'short_description': [],
        'missing_links': [],
    }

    for p in projects:
        pid = p.get('id', '?')
        title = p.get('title', pid)
        score = p.get('quality_score', 0)

        # Low score
        if score < 50:
            missing = []
            if not p.get('description', '').strip():
                missing.append('description')
            if not p.get('data_characteristics', '').strip():
                missing.append('data_characteristics')
            if not p.get('how_to_use', '').strip():
                missing.append('how_to_use')
            if not p.get('model_characteristics', '').strip():
                missing.append('model_characteristics')
            if not p.get('license', '').strip():
                missing.append('license')
            if not p.get('sdgs'):
                missing.append('SDGs')
            if not p.get('data_types'):
                missing.append('data_types')
            if not p.get('dataset_links') and not p.get('usecase_links') and not p.get('has_access_note'):
                missing.append('links')
            issues['low_score'].append({
                'title': title, 'id': pid, 'score': score, 'missing': missing
            })

        # License: flag raw URLs or values not in the known normalized set
        lic = p.get('license', '')
        if lic and (lic.startswith('http') or lic.startswith('\n') or lic not in KNOWN_LICENSE_VALUES):
            issues['license'].append({'title': title, 'id': pid, 'value': lic})

        # Organization field: flag entries with email addresses (likely person not org)
        orgs = p.get('organizations', '')
        if orgs and re.search(r'[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}', orgs, re.I):
            issues['org_person_names'].append({'title': title, 'id': pid, 'value': orgs})

        # Country issues: unknown country names
        for country in p.get('countries', []):
            if country not in KNOWN_COUNTRIES:
                issues['country'].append({'title': title, 'id': pid, 'value': country})

        # Short description
        desc = p.get('description', '')
        if desc.strip() and len(desc.strip()) < 50:
            issues['short_description'].append({
                'title': title, 'id': pid, 'length': len(desc.strip())
            })

    return projects, issues


def _url_likely_cause(status):
    """Map a status code or error name to a human-readable likely cause."""
    if isinstance(status, int):
        if status in (404, 410):
            return "Likely removed or renamed"
        if status in (403, 401):
            return "Likely bot detection -- probably works in browser"
        if status >= 500:
            return "Temporary server error -- retry later"
        return f"HTTP {status}"
    # String error names from requests exceptions
    if 'Timeout' in str(status):
        return "Request timed out -- server may be slow"
    if 'Connection' in str(status):
        return "Server unreachable -- may be down"
    return f"Network error ({status})"


def validate_urls(projects):
    """Check all HTTP URLs in the catalog for accessibility."""
    url_map = {}  # url -> [project_titles]
    for p in projects:
        title = p.get('title', p.get('id', '?'))
        for link in (p.get('dataset_links', []) + p.get('usecase_links', [])
                     + p.get('additional_resources', [])):
            url = link.get('url', '')
            if url.startswith('http'):
                url_map.setdefault(url, []).append(title)

    if not url_map:
        return []

    print(f"\n  Checking {len(url_map)} unique URLs...")
    results = check_urls(url_map.keys())

    broken = []
    for url, res in results.items():
        if not res['ok']:
            status = res['status'] if res['status'] is not None else res['error']
            broken.append({'url': url, 'status': status,
                           'likely_cause': _url_likely_cause(status),
                           'projects': url_map[url]})
    return broken


def print_console_summary(projects, issues):
    """Print a concise summary to console during build."""
    scores = [p.get('quality_score', 0) for p in projects]
    avg = sum(scores) / len(scores) if scores else 0

    print(f"\n{'='*60}")
    print(f"DATA QUALITY REPORT")
    print(f"{'='*60}")
    print(f"  {len(projects)} projects evaluated")
    print(f"  Average quality score: {avg:.0f}/100")
    print(f"  Score range: {min(scores)}-{max(scores)}")

    if issues['low_score']:
        print(f"\n  {len(issues['low_score'])} projects below score 50 (need attention):")
        for item in sorted(issues['low_score'], key=lambda x: x['score']):
            missing_str = ', '.join(item['missing']) if item['missing'] else 'various fields sparse'
            print(f"    [{item['score']:3d}] {item['title'][:60]} -- missing: {missing_str}")

    if issues['license']:
        print(f"\n  {len(issues['license'])} license values need attention (raw URLs or non-standard):")
        for item in issues['license']:
            print(f"    {item['title'][:50]}: {item['value'][:60]}")

    if issues['org_person_names']:
        print(f"\n  {len(issues['org_person_names'])} org fields contain email addresses (likely person not org):")
        for item in issues['org_person_names']:
            snippet = item['value'][:80].replace('\n', ' | ')
            print(f"    {item['title'][:50]}: {snippet}...")

    if issues['country']:
        unique_countries = set(item['value'] for item in issues['country'])
        print(f"\n  {len(unique_countries)} unrecognized country name(s): {', '.join(sorted(unique_countries))}")

    if issues['short_description']:
        print(f"\n  {len(issues['short_description'])} projects with very short descriptions (<50 chars)")

    if issues.get('broken_urls'):
        print(f"\n  {len(issues['broken_urls'])} flagged URLs (please verify manually in a browser):")
        for item in issues['broken_urls']:
            projects_str = ', '.join(t[:40] for t in item['projects'][:2])
            print(f"    [{item['status']}] {item['url'][:80]}")
            print(f"          used by: {projects_str}")
    elif 'broken_urls' in issues:
        print(f"\n  All URLs verified OK")

    print(f"{'='*60}\n")


def write_report(projects, issues, output_path):
    """Write a persistent markdown quality report."""
    scores = [p.get('quality_score', 0) for p in projects]
    avg = sum(scores) / len(scores) if scores else 0
    now = datetime.now().strftime('%Y-%m-%d %H:%M')

    lines = [
        f"# Data Quality Report",
        f"Generated: {now}",
        "",
        "## Summary",
        f"- **{len(projects)}** projects evaluated",
        f"- **Average score: {avg:.0f}/100** (range {min(scores)}-{max(scores)})",
        f"- **{len(issues['low_score'])}** projects below 50/100 (need attention)",
        f"- **{len(issues['license'])}** license values need review",
        f"- **{len(issues['org_person_names'])}** organization fields contain email addresses",
        f"- **{len(set(i['value'] for i in issues['country']))}** unrecognized country names",
    ]

    if 'broken_urls' in issues:
        lines.append(f"- **{len(issues['broken_urls'])}** flagged URLs (see details below)")

    lines.append("")

    if issues['low_score']:
        lines.append("## Projects Needing Attention (score < 50)")
        lines.append("")
        lines.append("| Project | Score | Missing Fields |")
        lines.append("|---|---|---|")
        for item in sorted(issues['low_score'], key=lambda x: x['score']):
            missing = ', '.join(item['missing']) if item['missing'] else '-'
            lines.append(f"| {item['title'][:60]} | {item['score']} | {missing} |")
        lines.append("")

    if issues['license']:
        lines.append("## License Values Needing Review")
        lines.append("")
        lines.append("| Project | Current Value |")
        lines.append("|---|---|")
        for item in issues['license']:
            val = item['value'].replace('|', '\\|').replace('\n', ' ')[:80]
            lines.append(f"| {item['title'][:60]} | `{val}` |")
        lines.append("")

    if issues['org_person_names']:
        lines.append("## Organization Fields with Email Addresses")
        lines.append("")
        lines.append("These entries may contain person names instead of organization names.")
        lines.append("")
        lines.append("| Project | Value (excerpt) |")
        lines.append("|---|---|")
        for item in issues['org_person_names']:
            val = item['value'].replace('|', '\\|').replace('\n', ' | ')[:100]
            lines.append(f"| {item['title'][:60]} | {val} |")
        lines.append("")

    if issues['country']:
        unique = sorted(set(item['value'] for item in issues['country']))
        lines.append("## Unrecognized Country Names")
        lines.append("")
        lines.append("These country names are not in the known list and will not appear on the map.")
        lines.append("")
        for c in unique:
            affected = [item['title'] for item in issues['country'] if item['value'] == c]
            lines.append(f"- **{c}** (used by: {', '.join(t[:40] for t in affected)})")
        lines.append("")

    if issues['short_description']:
        lines.append("## Very Short Descriptions (<50 characters)")
        lines.append("")
        lines.append("| Project | Length |")
        lines.append("|---|---|")
        for item in issues['short_description']:
            lines.append(f"| {item['title'][:60]} | {item['length']} chars |")
        lines.append("")

    if issues.get('broken_urls'):
        lines.append("## Flagged URLs")
        lines.append("")
        lines.append("The following URLs were flagged by automated checks during the build. "
                      "These checks use HTTP requests, not a real browser, so false positives "
                      "are common -- many websites block automated requests even though they work "
                      "fine in a browser. Some links may genuinely be broken. "
                      "**Please check each URL manually in a browser and confirm whether it works.**")
        lines.append("")
        lines.append("All flagged links are still shown on the website. No links are removed automatically.")
        lines.append("")
        lines.append("| URL | Status | Used By |")
        lines.append("|---|---|---|")
        for item in issues['broken_urls']:
            url = item['url'].replace('|', '\\|')
            projects_str = ', '.join(t[:40] for t in item['projects'])
            lines.append(f"| {url} | {item['status']} | {projects_str} |")
        lines.append("")

    lines.append("## Score Distribution")
    lines.append("")
    brackets = [(90, 100), (70, 89), (50, 69), (30, 49), (0, 29)]
    for lo, hi in brackets:
        count = sum(1 for s in scores if lo <= s <= hi)
        bar = '#' * count
        lines.append(f"- **{lo}-{hi}**: {count} projects {bar}")
    lines.append("")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    print(f"Quality report written to {output_path}")


def data_type_note(cell):
    """Quality note for a Data Type cell, or None when every value is in KNOWN_DATA_TYPES.

    Splits on commas and semicolons, as generate_catalog_data.py does.
    """
    if not isinstance(cell, str) or not cell.strip():
        return None
    values = [v.strip() for v in re.split(r'[,;]', cell) if v.strip()]
    parts = []
    unknown = [v for v in values if v not in KNOWN_DATA_TYPES]
    if unknown:
        parts.append("Unrecognized data type(s): " + ", ".join(repr(v) for v in unknown) + ".\n"
                     "Valid entries: " + ", ".join(KNOWN_DATA_TYPES))
    if 'Satellite Imagery' in values and 'Geospatial' not in values:
        parts.append("Satellite Imagery is always tied to places on a map: add Geospatial to this cell.")
    return "\n".join(parts) or None


def build_row_notes(excel_path, broken_urls=None):
    """Read Excel and build per-row quality notes keyed by Excel row index.

    Returns dict: {row_index: {column_name: note_text}}
    Row indices are 0-based (matching df.iterrows), and map to sheet row = idx + 3
    (1-indexed + header row + explanation row).
    """
    import pandas as pd
    from utils import resolve_project_id, extract_http_links

    broken_set = {item['url'] for item in (broken_urls or [])}
    broken_info = {item['url']: item for item in (broken_urls or [])}

    df = pd.read_excel(excel_path)
    row_notes = {}

    # Explanation rows are no project, and the Sheet protects them: a note there fails the batch.
    for idx, row in project_rows(df):
        notes = {}

        # License check
        lic = row.get(COL_LICENSE, '')
        if isinstance(lic, str) and lic.strip():
            lower = lic.strip().lower()
            if lower.startswith('http'):
                notes[COL_LICENSE] = (
                    "Consider using a short license name instead of a URL.\n"
                    "Standard formats: CC-BY 4.0, CC0 1.0, MIT, Apache 2.0"
                )
            elif lic.strip() not in KNOWN_LICENSE_VALUES:
                notes[COL_LICENSE] = (
                    f"Unrecognized license value: '{lic.strip()}'.\n"
                    "Standard formats: CC-BY 4.0, CC0 1.0, MIT, Apache 2.0, AGPL 3.0, ODbL 1.0"
                )

        # Organization check: email in org field
        orgs = row.get(COL_ORGS, '')
        if isinstance(orgs, str) and re.search(r'[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}', orgs, re.I):
            notes[COL_ORGS] = (
                "This field should list organization names, not contact persons.\n"
                "Consider moving personal contact info to the Point of Contact column."
            )

        # Description check
        desc = row.get(COL_DESCRIPTION, '')
        if not isinstance(desc, str) or not desc.strip() or (isinstance(desc, float)):
            notes[COL_DESCRIPTION] = (
                "A description helps users understand what this project offers.\n"
                "Aim for 2-3 sentences explaining the purpose and potential uses."
            )
        elif len(str(desc).strip()) < 50:
            notes[COL_DESCRIPTION] = (
                "This description is very short. Consider expanding it to 2-3 sentences\n"
                "to help users understand what this project offers."
            )

        # Data characteristics check
        data_chars = row.get(COL_DATA_CHARS, '')
        if not isinstance(data_chars, str) or not data_chars.strip() or (isinstance(data_chars, float)):
            notes[COL_DATA_CHARS] = (
                "Adding data characteristics helps users evaluate if this dataset\n"
                "fits their needs (e.g., format, size, coverage, annotation details)."
            )

        # How-to-use check
        how_to = row.get(COL_HOW_TO_USE, '')
        if not isinstance(how_to, str) or not how_to.strip() or (isinstance(how_to, float)):
            notes[COL_HOW_TO_USE] = (
                "A how-to-use section helps users get started with this resource.\n"
                "Describe concrete steps for working with the data or model."
            )

        # Model/use-case characteristics check
        model_chars = row.get(COL_MODEL_CHARS, '')
        if not isinstance(model_chars, str) or not model_chars.strip() or (isinstance(model_chars, float)):
            notes[COL_MODEL_CHARS] = (
                "Model/use-case characteristics help users understand the technical details.\n"
                "Describe the model type, architecture, performance, or use-case specifics."
            )

        # Broken URL checks
        if broken_set:
            for col_name in (COL_DATASET_LINK, COL_USECASE_LINKS):
                cell_text = row.get(col_name, '')
                if not isinstance(cell_text, str) or not cell_text.strip():
                    continue
                bad = []
                for link in extract_http_links(cell_text):
                    url = link['url']
                    if url in broken_set:
                        info = broken_info[url]
                        bad.append(f"  {url} (status: {info['status']})")
                if bad:
                    notes[col_name] = (
                        "Flagged link(s) -- please verify in a browser:\n"
                        + "\n".join(bad)
                        + "\n(Automated checks can produce false positives from bot detection.)"
                    )

        # Data type vocabulary check
        type_note = data_type_note(row.get(COL_DATA_TYPE, ''))
        if type_note:
            notes[COL_DATA_TYPE] = type_note

        if notes:
            row_notes[idx] = notes

    return row_notes


NOTE_PREFIX = '[Auto-check]'


def _has_paragraph(note, prefix):
    return any(part.lstrip().startswith(prefix) for part in (note or '').split('\n\n'))


def write_notes_to_sheet(row_notes, credentials_path, links_checked=True):
    """Write the quality hints as cell notes in one batch, and take back the hint of every cell whose
    finding is gone. Only the [Auto-check] paragraph changes: people's text, [Keep] lines and
    sheet_corrections.py's [Source check] records stay (sheet_notes.merge_note). Protected cells are
    left out, because the API refuses the whole batch for one of them. Without the protected ranges
    or the existing notes nothing is written: a blind write could erase what people wrote.
    links_checked is False when the links were not checked (no --check-urls, or the check failed):
    then a link cell's hint stays, since its finding is unknown rather than gone."""
    import gspread
    _client, spreadsheet, sheet = get_gsheet_client(credentials_path)
    headers = sheet.row_values(1)

    # Build a lookup from actual sheet header -> 1-based column index
    header_to_idx = {}
    for i, h in enumerate(headers):
        header_to_idx[h.strip()] = i + 1

    # Map canonical column names to sheet column indices using aliases
    col_indices = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            stripped = alias.strip()
            if stripped in header_to_idx:
                col_indices[canonical] = header_to_idx[stripped]
                if stripped != canonical:
                    print(f"  Matched column '{canonical}' -> sheet header '{stripped}'")
                break
        if canonical not in col_indices:
            print(f"  WARNING: Could not find sheet column for '{canonical}'")

    try:
        protected = read_protected(spreadsheet, sheet)
        existing_notes_grid = sheet.get_notes(default_empty_value='')  # one call, list of rows
    except Exception as e:
        print(f"  Could not read the Sheet's protected ranges or notes ({e}); no notes written.")
        return

    def existing(r, c):
        """The note at zero-based row r, column c."""
        if r < len(existing_notes_grid) and c < len(existing_notes_grid[r]):
            return existing_notes_grid[r][c]
        return ''

    # The hint each cell should carry, by zero-based (row, column). Excel row idx is Sheet row
    # idx + 3, one-based: the header and the first explanation row are not in the Excel.
    wanted = {}
    for row_idx, notes in row_notes.items():
        for col_name, note_text in notes.items():
            col_idx = col_indices.get(col_name)
            if col_idx is not None:
                wanted[(row_idx + 2, col_idx - 1)] = f"{NOTE_PREFIX} {note_text}"
    # A cell that still holds a hint but has no finding any more gets its hint taken back.
    unchecked = set() if links_checked else {
        col_indices[name] - 1 for name in (COL_DATASET_LINK, COL_USECASE_LINKS) if name in col_indices}
    for r, row in enumerate(existing_notes_grid):
        if r == 0:
            continue  # the header
        for c, note in enumerate(row):
            if c in unchecked:
                continue
            if (r, c) not in wanted and _has_paragraph(note, NOTE_PREFIX):
                wanted[(r, c)] = ''

    batch_notes, skipped, cleared = {}, [], 0
    for (r, c), paragraph in sorted(wanted.items()):
        cell = gspread.utils.rowcol_to_a1(r + 1, c + 1)
        if is_protected(r, c, protected):
            skipped.append(cell)
            continue
        new = merge_note(existing(r, c), NOTE_PREFIX, paragraph)
        if new != existing(r, c):
            batch_notes[cell] = new
            cleared += not paragraph

    if skipped:
        print(f"  Left out {len(skipped)} protected cell(s): {', '.join(skipped)}")
    if not batch_notes:
        print("  No notes to write.")
        return

    try:
        sheet.update_notes(batch_notes)
        print(f"  Updated {len(batch_notes)} note(s) in the Google Sheet ({cleared} hint(s) taken back)")
    except Exception as e:
        print(f"  Error writing batch notes: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    if not os.path.exists(args.input):
        print(f"Error: {args.input} not found. Run generate_catalog_data.py first.")
        exit(1)

    projects, issues = validate_catalog(args.input)

    urls_checked = False
    if args.check_urls:
        try:
            issues['broken_urls'] = validate_urls(projects)
            urls_checked = True
        except Exception as e:
            print(f"  Warning: URL validation failed ({e}), skipping")
            issues['broken_urls'] = []

    print_console_summary(projects, issues)
    write_report(projects, issues, args.output)

    if args.write_notes:
        if not os.path.exists(args.credentials):
            print(f"Error: Credentials file '{args.credentials}' not found. Cannot write notes to sheet.")
            exit(1)
        if not os.path.exists(args.excel):
            print(f"Error: Excel file '{args.excel}' not found. Cannot map rows for notes.")
            exit(1)

        print("Writing quality notes to Google Sheet...")
        try:
            # Also with no findings: the hints of fixed cells are taken back.
            write_notes_to_sheet(build_row_notes(args.excel, issues.get('broken_urls')), args.credentials,
                                 links_checked=urls_checked)
        except Exception as e:
            print(f"  Warning: Could not write notes to Google Sheet: {e}")
            import traceback
            traceback.print_exc()
