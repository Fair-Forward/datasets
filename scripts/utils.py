import os
import re
import pandas as pd

PROJECTS_DIR = os.path.join("public", "projects")

# Public site identity (single source of truth for every generator that emits
# absolute URLs: SEO pages, sitemap, and the public API).
SITE_BASE = "https://fair-forward.github.io/datasets/"  # authoritative base, trailing slash
SITE_NAME = "FAIR Forward"                              # keep in sync with src/utils/site.js

# The documentation score's ceiling (generate_catalog_data.py); the default order adds
# ranking.js's activity boost on top, and the CHAOSS methodology page states both.
QUALITY_SCORE_MAX = 100

# Web analytics: Umami Cloud, EU region. Cookieless and stores no personal data, so the
# site needs no consent banner; what it does collect is described at /privacy/.
#
# The Website ID is public by design (it ships in the page source), so it is committed
# rather than injected at build time -- the team rebuilds through GitHub Actions and must
# not need a secret for this. Paste the ID from the Umami dashboard here AND in the tag in
# index.html, which cannot import this module. scripts/check_head_parity.py fails the build
# if the two drift.
# data-domains keeps `npm run dev` and `npm run preview` out of the numbers: the tracker
# only reports when the page is served from this hostname. Worth knowing that a wrong value
# here records nothing at all, silently -- so if the dashboard flatlines, check this first.
UMAMI_WEBSITE_ID = "7a91a77f-68bb-428e-b40e-fea84d0bf1c9"
UMAMI_DOMAIN = "fair-forward.github.io"
ANALYTICS = ('<script defer src="https://cloud.umami.is/script.js" '
             'data-website-id="{}" data-domains="{}"></script>'.format(
                 UMAMI_WEBSITE_ID, UMAMI_DOMAIN))

# Content-Security-Policy for every generated page. Mirrors the meta tag in
# index.html, which cannot import this and must be edited alongside it.
#
# The two umami.is hosts are exactly what the tracker touches and no more: the script is
# served from cloud.umami.is, and with no data-host-url set it POSTs to the gateway, which
# routes by Website ID rather than by region. Both were confirmed against a live page load
# rather than read off the docs. Widen this only against an observed request.
CSP = ("default-src 'self'; script-src 'self' https://cloud.umami.is; "
       "style-src 'self' 'unsafe-inline' "
       "https://cdnjs.cloudflare.com https://fonts.googleapis.com; img-src 'self' https: data:; "
       "connect-src 'self' https://cdn.jsdelivr.net https://gateway.umami.is; "
       "font-src 'self' https://cdnjs.cloudflare.com "
       "https://fonts.gstatic.com; frame-src 'none';")

# The site's type face, loaded from Google Fonts (permitted by the CSP above).
# index.html and public/privacy/index.html hold literal copies of this URL.
FONT_HREF = ("https://fonts.googleapis.com/css2?family=Hanken+Grotesk:"
             "wght@400;500;600;700;800&display=swap")

# Google Sheet configuration (single source of truth)
GOOGLE_SHEET_ID = "18sgZgPGZuZjeBTHrmbr1Ra7mx8vSToUqnx8vCjhIp0c"
GOOGLE_SHEET_GID = 756053104
DEFAULT_CREDENTIALS_PATH = "data_sources/google_sheets_api/service_account_JN.json"

# Country name to ISO Alpha-2 code mapping (canonical list for all scripts)
COUNTRY_ISO_MAP = {
    'Kenya': 'KE', 'India': 'IN', 'South Africa': 'ZA', 'Ghana': 'GH',
    'Rwanda': 'RW', 'Uganda': 'UG', 'Indonesia': 'ID', 'Nigeria': 'NG',
    'Tanzania': 'TZ', 'Ecuador': 'EC', 'DRC': 'CD', 'Congo': 'CG',
    'Democratic Republic of the Congo': 'CD', 'Democratic Republic of Congo': 'CD',
    'Benin': 'BJ', 'Colombia': 'CO',
    "Cote d'Ivoire": 'CI', 'Ivory Coast': 'CI', 'Angola': 'AO',
    'Mozambique': 'MZ', 'Zambia': 'ZM', 'Niger': 'NE', 'Togo': 'TG',
    'Cameroon': 'CM', 'Madagascar': 'MG', 'Pakistan': 'PK', 'Malawi': 'MW',
    'Ethiopia': 'ET', 'Senegal': 'SN', 'Mali': 'ML', 'Burkina Faso': 'BF',
    'Bangladesh': 'BD', 'Nepal': 'NP', 'Sri Lanka': 'LK', 'Myanmar': 'MM',
    'Thailand': 'TH', 'Vietnam': 'VN', 'Cambodia': 'KH', 'Laos': 'LA',
    'Philippines': 'PH', 'Malaysia': 'MY', 'Peru': 'PE', 'Bolivia': 'BO',
    'Brazil': 'BR', 'Argentina': 'AR', 'Chile': 'CL', 'Mexico': 'MX',
    'Guatemala': 'GT', 'Honduras': 'HN', 'Nicaragua': 'NI', 'Costa Rica': 'CR',
    'Panama': 'PA',
}
KNOWN_COUNTRIES = set(COUNTRY_ISO_MAP.keys())

# The Sheet's Data Type vocabulary (the type filter and card tags). Geospatial: tied to places on a
# map. Satellite Imagery / Drone Imagery: the project used pictures from that source; Satellite
# Imagery always comes together with Geospatial. validate_data.py flags any other value.
KNOWN_DATA_TYPES = ('Drone Imagery', 'Geospatial', 'Images', 'Meteorological', 'Other',
                    'Satellite Imagery', 'Tabular', 'Text', 'Voice')


def clean_country_list(country_text):
    """Split country text into clean list, handling slash-separated region qualifiers."""
    if not country_text or not isinstance(country_text, str):
        return []
    parts = re.split(r',|\s+and\s+|;', country_text)
    countries = []
    for part in parts:
        country = part.strip()
        if not country:
            continue
        # Split "Benin/West Africa" -> take the country name (first part)
        if '/' in country:
            country = country.split('/')[0].strip()
        if country:
            countries.append(country)
    return countries


def split_places(names):
    """Split catalog `countries` into ISO-coded countries and uncoded regions.

    The column mixes granularities ("Kenya" alongside "West Africa" and "Global"),
    which a consumer cannot resolve from the strings alone. COUNTRY_ISO_MAP decides:
    anything it codes is a country, anything left over is published as a region
    rather than silently dropped or passed off as a country.
    """
    countries, regions = [], []
    for name in names:
        iso2 = COUNTRY_ISO_MAP.get(name)
        if iso2:
            countries.append({"name": name, "iso2": iso2})
        else:
            regions.append(name)
    return countries, regions


def count_countries(names):
    """Number of distinct countries among place names, counted by ISO code.

    Uses split_places(), the rule the public API publishes, so regional and global
    scopes ("East Africa", "Global") are not counted, and two spellings of one country
    ("DRC", "Democratic Republic of Congo") count once.
    """
    countries, _ = split_places(names)
    return len({country["iso2"] for country in countries})


def get_gsheet_client(credentials_path=None):
    """Authenticate with Google Sheets and return (client, spreadsheet, sheet)."""
    import gspread
    from oauth2client.service_account import ServiceAccountCredentials

    creds_path = credentials_path or DEFAULT_CREDENTIALS_PATH
    scope = ['https://spreadsheets.google.com/feeds',
             'https://www.googleapis.com/auth/drive']
    credentials = ServiceAccountCredentials.from_json_keyfile_name(creds_path, scope)
    client = gspread.authorize(credentials)
    spreadsheet = client.open_by_key(GOOGLE_SHEET_ID)
    sheet = spreadsheet.get_worksheet_by_id(GOOGLE_SHEET_GID)
    return client, spreadsheet, sheet


def normalize_sheet_link_cell(value):
    """Strip and normalize Dataset Link / Model Use-Case cell values."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if not isinstance(value, str):
        return str(value).strip()
    return value.strip()


# Marker prefix used by scripts/enrich_data.py when auto-filling empty cells
# with text extracted from linked project resources. Kept here as the single
# source of truth so scripts/generate_catalog_data.py (scoring/detection) and
# scripts/enrich_data.py (writing) cannot drift apart.
AUTO_ENRICHED_PREFIX = "[Auto-enriched from linked project resources]"


def is_auto_enriched(text):
    """True if text begins with the AUTO_ENRICHED_PREFIX marker."""
    if not isinstance(text, str):
        return False
    return text.lstrip().startswith(AUTO_ENRICHED_PREFIX)


_DANGEROUS_SCHEMES = ('javascript:', 'data:', 'vbscript:', 'file:')


def _is_safe_url(url):
    """Reject URLs with dangerous schemes (XSS prevention)."""
    lower = url.lower().strip()
    return not any(lower.startswith(s) for s in _DANGEROUS_SCHEMES)


def _clean_url(url):
    """Strip trailing punctuation that is sentence-ending, not part of the URL."""
    return url.rstrip('.;,')


# Headers for URL reachability checks. The quick pass uses a plain agent; failures are
# retried with browser-like headers because many hosts block non-browser requests.
_QUICK_HEADERS = {'User-Agent': 'FairForward-DataCatalog/1.0'}
_BROWSER_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
}


def _request_url(url, headers, timeout=10):
    """HEAD a URL (GET fallback on 403/405). Returns (url, status_code, error_name)."""
    import requests
    try:
        resp = requests.head(url, timeout=timeout, allow_redirects=True, headers=headers)
        if resp.status_code in (403, 405):
            resp = requests.get(url, timeout=timeout, allow_redirects=True,
                                stream=True, headers=headers)
            resp.close()
        return url, resp.status_code, None
    except requests.exceptions.RequestException as e:
        return url, None, type(e).__name__


def check_urls(urls, max_workers=10):
    """Check a collection of http(s) URLs for reachability.

    Two passes: a quick concurrent check, then a browser-header retry for anything that
    failed (bot detection produces many false negatives on the first pass). Unsafe schemes
    and non-http URLs are skipped.

    Returns dict: {url: {'ok': bool, 'status': int|None, 'error': str|None}}.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    unique = [u for u in dict.fromkeys(urls)
              if isinstance(u, str) and u.startswith('http') and _is_safe_url(u)]
    results = {}
    if not unique:
        return results

    failed = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(_request_url, u, _QUICK_HEADERS): u for u in unique}
        for future in as_completed(futures):
            url, status, error = future.result()
            if error or (status and status >= 400):
                failed.append(url)
            else:
                results[url] = {'ok': True, 'status': status, 'error': None}

    if failed:
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(_request_url, u, _BROWSER_HEADERS): u for u in failed}
            for future in as_completed(futures):
                url, status, error = future.result()
                ok = not error and not (status and status >= 400)
                results[url] = {'ok': ok, 'status': status, 'error': error}

    return results


def extract_http_links(text):
    """
    Extract http(s) links only (for Dataset Link / Model/Use-Case columns).
    Returns list of dicts: {'name': str, 'url': str}.
    """
    if not text or (isinstance(text, float) and pd.isna(text)) or not isinstance(text, str):
        return []

    urls = []
    markdown_pattern = r"\[([^\]]+)\]\(([^)]+)\)"
    for name, url in re.findall(markdown_pattern, text):
        url = _clean_url(url.strip())
        if url.startswith("http") and _is_safe_url(url):
            urls.append({"name": name.strip(), "url": url})

    url_pattern = r"https?://[^\s,;)\]>]+"
    for url in re.findall(url_pattern, text):
        url = _clean_url(url.strip())
        if url not in [u["url"] for u in urls]:
            urls.append({"name": "Link", "url": url})

    return urls


def extract_links_allow_site_paths(text):
    """
    Extract http(s) links and markdown targets that are site-relative (start with /).
    Used for additional resources and hosted PDFs under public/projects/...
    """
    if not text or (isinstance(text, float) and pd.isna(text)) or not isinstance(text, str):
        return []

    urls = []
    markdown_pattern = r"\[([^\]]+)\]\(([^)]+)\)"
    for name, url in re.findall(markdown_pattern, text):
        url = _clean_url(url.strip())
        if (url.startswith("http") or url.startswith("/")) and _is_safe_url(url):
            urls.append({"name": name.strip(), "url": url})

    url_pattern = r"https?://[^\s,;)\]>]+"
    for url in re.findall(url_pattern, text):
        url = _clean_url(url.strip())
        if url not in [u["url"] for u in urls]:
            urls.append({"name": "Link", "url": url})

    return urls



def merge_access_note_link_columns(dataset_text, usecase_text):
    """Join non-empty link-column text (dataset first, then use-case). Dedup if identical."""
    d = normalize_sheet_link_cell(dataset_text)
    u = normalize_sheet_link_cell(usecase_text)
    if d and u and d == u:
        return d
    parts = []
    if d:
        parts.append(d)
    if u:
        parts.append(u)
    return "\n\n".join(parts)


def documents_dir_has_files(project_id):
    """True if public/projects/<id>/documents/ exists and contains at least one non-hidden file."""
    if not project_id:
        return False
    doc_dir = os.path.join(PROJECTS_DIR, project_id, "documents")
    if not os.path.isdir(doc_dir):
        return False
    try:
        for _root, _dirs, files in os.walk(doc_dir):
            for f in files:
                if f and not f.startswith("."):
                    return True
    except OSError:
        pass
    return False


def project_rows(df):
    """(index, row) for the Sheet's project rows, skipping its explanation block.

    Under the header the Sheet keeps explanation rows ("Valid entries: ..." in every column) that
    have no Project ID. build_and_sync.py drops only the first of them, so every row above the
    first Project ID is treated as explanation. A project further down without an ID still counts
    (it gets a title-derived ID and a warning), and without any Project ID at all every row
    counts, so an older export cannot empty the catalogue. A skipped row that does not read like
    an explanation is reported, since it may be a new project inserted above the first ID.
    """
    if 'Project ID' not in df.columns:
        yield from df.iterrows()
        return
    # Same notion of "has an ID" as resolve_project_id: any non-empty, non-NaN value.
    has_id = df['Project ID'].map(lambda v: pd.notna(v) and bool(str(v).strip()))
    if not has_id.any():
        yield from df.iterrows()
        return
    first = int(has_id.to_numpy().argmax())
    for index, row in df.iloc[:first].iterrows():
        cells = [str(v) for v in row.tolist() if pd.notna(v) and str(v).strip()]
        if cells and not any(c.lstrip().lower().startswith('valid entries') for c in cells):
            print(f"WARNING Row {index}: skipped as a Sheet explanation row (above the first "
                  f"Project ID) but reads like a project; give it a Project ID if it is one.")
    yield from df.iloc[first:].iterrows()


def row_included_for_catalog_or_insights(row, row_idx=None):
    """
    Match catalog inclusion: http link(s), any non-empty text in link columns,
    or documents/ with files (after resolve).
    """
    dataset_link_text = row.get("Dataset Link", "")
    usecase_link_text = row.get("Model/Use-Case Links", "")

    if extract_http_links(dataset_link_text) or extract_http_links(usecase_link_text):
        return True
    if normalize_sheet_link_cell(dataset_link_text) or normalize_sheet_link_cell(usecase_link_text):
        return True

    normalized_project_id, _src, error_msg = resolve_project_id(
        row, row_idx=row_idx
    )
    if not error_msg and normalized_project_id and documents_dir_has_files(
        normalized_project_id
    ):
        return True
    return False


def normalize_for_directory(text, max_words=6, max_length=50):
    """
    Normalize text for use as a directory name.
    Truncates long titles to keep directory names manageable.
    
    Args:
        text: Text to normalize
        max_words: Maximum number of words to use (default: 6)
        max_length: Maximum length of normalized string (default: 50)
    """
    if not text or (isinstance(text, float) and pd.isna(text)) or not isinstance(text, str):
        return ""
    
    # Truncate to first N words if text is very long
    words = text.split()
    if len(words) > max_words:
        text = ' '.join(words[:max_words])
    
    # Convert to lowercase, replace spaces with underscores, remove special characters
    normalized = re.sub(r'[^a-z0-9_]', '', text.lower().replace(' ', '_'))
    
    # Truncate to max_length if still too long
    if len(normalized) > max_length:
        normalized = normalized[:max_length]
    
    return normalized

def resolve_project_id(row, projects_dir=PROJECTS_DIR, row_idx=None):
    """
    Resolve project ID with smart fallback logic:
    1. Try Project ID from column (if exists and directory exists)
    2. Try Dataset Speaking Titles
    3. Try Use Case Speaking Title
    4. Try OnSite Name
    5. Try Project ID as final fallback
    
    Returns: (normalized_id, source, error_message)
    """
    project_id = row.get('Project ID', '')
    dataset_speaking_title = row.get('Dataset Speaking Titles', '')
    usecase_speaking_title = row.get('Use Case Speaking Title', '')
    onsite_name = row.get('OnSite Name', '')
    
    # Check if projects directory exists
    if not os.path.exists(projects_dir):
        os.makedirs(projects_dir, exist_ok=True)
    
    existing_dirs = set(os.listdir(projects_dir)) if os.path.exists(projects_dir) else set()
    
    # Priority 1: Project ID (always use if available - stable identifier)
    if project_id and not pd.isna(project_id):
        normalized_id = normalize_for_directory(str(project_id))
        if normalized_id:
            return (normalized_id, "Project ID", None)
    
    # Priority 2: Dataset Speaking Titles
    if dataset_speaking_title and not pd.isna(dataset_speaking_title):
        normalized_id = normalize_for_directory(str(dataset_speaking_title))
        if normalized_id:
            if normalized_id in existing_dirs:
                # Directory exists - use it (title-based names are more reliable)
                # Warn if Project ID doesn't match (potential mismatch)
                if project_id and not pd.isna(project_id):
                    existing_normalized = normalize_for_directory(str(project_id))
                    if existing_normalized != normalized_id:
                        print(f"WARNING Row {row_idx}: Directory '{normalized_id}' exists but Project ID '{project_id}' would create '{existing_normalized}'. Using existing directory.")
                return (normalized_id, "Dataset Speaking Titles (existing)", None)
            # New directory - check for potential collision with Project ID
            if project_id and not pd.isna(project_id):
                existing_normalized = normalize_for_directory(str(project_id))
                if existing_normalized and existing_normalized in existing_dirs and existing_normalized != normalized_id:
                    error_msg = f"Row {row_idx}: Collision detected! Title generates '{normalized_id}' but Project ID '{project_id}' points to existing directory '{existing_normalized}'. Please resolve manually."
                    return (None, None, error_msg)
            return (normalized_id, "Dataset Speaking Titles", None)
    
    # Priority 3: Use Case Speaking Title
    if usecase_speaking_title and not pd.isna(usecase_speaking_title):
        normalized_id = normalize_for_directory(str(usecase_speaking_title))
        if normalized_id:
            if normalized_id in existing_dirs:
                # Directory exists - use it
                if project_id and not pd.isna(project_id):
                    existing_normalized = normalize_for_directory(str(project_id))
                    if existing_normalized != normalized_id:
                        print(f"WARNING Row {row_idx}: Directory '{normalized_id}' exists but Project ID '{project_id}' would create '{existing_normalized}'. Using existing directory.")
                return (normalized_id, "Use Case Speaking Title (existing)", None)
            # New directory - check for potential collision
            if project_id and not pd.isna(project_id):
                existing_normalized = normalize_for_directory(str(project_id))
                if existing_normalized and existing_normalized in existing_dirs and existing_normalized != normalized_id:
                    error_msg = f"Row {row_idx}: Collision detected! Title generates '{normalized_id}' but Project ID '{project_id}' points to existing directory '{existing_normalized}'. Please resolve manually."
                    return (None, None, error_msg)
            return (normalized_id, "Use Case Speaking Title", None)
    
    # Priority 4: OnSite Name
    if onsite_name and not pd.isna(onsite_name):
        normalized_id = normalize_for_directory(str(onsite_name))
        if normalized_id:
            if normalized_id in existing_dirs:
                # Directory exists - use it
                if project_id and not pd.isna(project_id):
                    existing_normalized = normalize_for_directory(str(project_id))
                    if existing_normalized != normalized_id:
                        print(f"WARNING Row {row_idx}: Directory '{normalized_id}' exists but Project ID '{project_id}' would create '{existing_normalized}'. Using existing directory.")
                return (normalized_id, "OnSite Name (existing)", None)
            # New directory - check for potential collision
            if project_id and not pd.isna(project_id):
                existing_normalized = normalize_for_directory(str(project_id))
                if existing_normalized and existing_normalized in existing_dirs and existing_normalized != normalized_id:
                    error_msg = f"Row {row_idx}: Collision detected! Title generates '{normalized_id}' but Project ID '{project_id}' points to existing directory '{existing_normalized}'. Please resolve manually."
                    return (None, None, error_msg)
            return (normalized_id, "OnSite Name", None)
    
    # Priority 5: Project ID as final fallback (even if directory doesn't exist)
    if project_id and not pd.isna(project_id):
        normalized_id = normalize_for_directory(str(project_id))
        if normalized_id:
            return (normalized_id, "Project ID (fallback)", None)
    
    # No valid ID found
    error_msg = f"Row {row_idx}: No valid title or Project ID found. Please provide at least one of: Dataset Speaking Titles, Use Case Speaking Title, OnSite Name, or Project ID."
    return (None, None, error_msg)
