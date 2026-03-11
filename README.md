# Freemir Social Media Scraper

A lightweight Streamlit web app for scraping Instagram and TikTok posts via Apify and exporting structured results as Excel files. Supports both single-post detail scraping and bulk multi-link scraping.

---

## What It Does

The app provides two scraping modes across two platforms:

**Specific (Detail) Mode**
Enter a single post or video URL. The app fetches full post metadata, owner/profile information, and optionally scrapes comments. Results are exported as a three-sheet Excel file: general profile info, post stats, and comments.

**General (Bulk) Mode**
Paste multiple URLs (one per line). The app iterates through each link, fetches core post metrics, and consolidates everything into a single flat Excel sheet — one row per post. Useful for building performance tables across many posts at once.

Both modes support **Instagram** and **TikTok**. TikTok short links (`vt.tiktok.com` / `vm.tiktok.com`) are automatically resolved to full video URLs before scraping.

---

## Tech Stack

| Layer | Technology |
|---|---|
| UI Framework | Streamlit |
| Language | Python 3.9+ |
| Scraping Backend | Apify (via `apify-client`) |
| Instagram Scraper | `apify/instagram-scraper` + `apify/instagram-comment-scraper` |
| TikTok Scraper | `clockworks/tiktok-video-scraper` + `clockworks/tiktok-comments-scraper` |
| Data Processing | pandas |
| Excel Export | xlsxwriter (write) + openpyxl (compat) |
| Short-link Resolution | `requests` (HTTP redirect follow) |

---

## Project Structure

```
.
├── app.py           # Entire application — UI, scraping logic, parsing, Excel export
└── requirements.txt # Python dependencies
```

This is intentionally a single-file app. All logic lives in `app.py`, organized into clearly separated sections.

---

## Requirements

```txt
streamlit>=1.31
apify-client>=1.7.0
pandas>=2.0
openpyxl>=3.1
xlsxwriter>=3.1
```

Install with:
```bash
pip install -r requirements.txt
```

---

## How to Run

```bash
streamlit run app.py
```

The app will open in your browser at `http://localhost:8501`.

No environment variables or config files are needed. Your Apify API token is entered directly in the UI at runtime (masked as a password field).

---

## How to Get an Apify Token

1. Sign up or log in at [apify.com](https://apify.com)
2. Go to **Settings → Integrations → API token**
3. Copy your personal API token and paste it into the app's token field

The Apify actors used (`instagram-scraper`, `instagram-comment-scraper`, `tiktok-video-scraper`, `tiktok-comments-scraper`) must be accessible under your Apify account. They are publicly available actors and work with a free-tier account, subject to Apify usage limits.

---

## Code Structure (inside `app.py`)

The file is organized into labeled sections:

| Section | What it contains |
|---|---|
| `CONFIG` | Actor IDs, URL regexes, stopword list |
| `UI / CSS` | `inject_css()` — custom Streamlit styles (DM Sans font, gradient buttons, tabs) |
| `Helpers` | `safe_get`, `safe_get_path`, `to_int`, `df_text`, date formatters, filename counter |
| `URL Parsing` | `parse_links_from_textarea`, `sanitize_ig_url`, `sanitize_tt_url`, `resolve_tiktok_shortlink` |
| `Keyword` | `tokenize_for_keywords`, `keyword_per_comment` — lightweight per-comment keyword extraction |
| `Apify runner` | `apify_run` — generic wrapper that calls any actor and returns dataset items |
| `Instagram fetch/parse` | `ig_fetch_post`, `ig_fetch_profile_by_username`, `ig_fetch_comments`, and three `ig_parse_*` functions |
| `TikTok fetch/parse` | `tt_fetch_video`, `tt_fetch_comments`, and three `tt_parse_*` functions |
| `Excel builders` | `build_excel_specific_all_text` (3-sheet), `build_excel_general_all_text` (1-sheet flat) |
| `App` | `main()` — Streamlit UI flow, mode routing, data assembly, download button |

---

## Excel Output

### Specific Mode — 3 sheets

| Sheet | Contents |
|---|---|
| `01_general` | Platform, post URL, account username, follower/following counts, verification status, bio, scraped date, export time |
| `02_post` | Post date, caption, type, likes, comment count, hashtags, video duration, play/view counts, thumbnail URL, export time |
| `03_comments` | Username, profile URL, comment text, likes, top 3 keywords (auto-extracted), timestamp |

### General (Bulk) Mode — 1 sheet

One row per post with: account name, username, post date, post link, play count, likes, comment count, hashtags, video duration, scraped date, and export time.

For **Instagram bulk**, there is also a `boost_type` column (boosted / not_boosted) set by a UI toggle.

For **TikTok bulk**, `input_link` and `resolved_link` columns are included so you can verify that short links were resolved correctly.

All cells are exported as **text** (Excel `@` format) to prevent numbers from being misformatted by Excel (e.g. video IDs read as scientific notation).

---

## TikTok Short Link Support

Short links (`vt.tiktok.com`, `vm.tiktok.com`) are resolved to full `www.tiktok.com/@.../video/...` URLs before being passed to Apify. This is done by following HTTP redirects with `requests.get(..., allow_redirects=True)`. The resolved URL is what gets scraped and stored.

If resolution fails (network timeout or other error), the original URL is used as fallback and the app continues without crashing.

---

## Per-Comment Keyword Extraction

For each scraped comment, `keyword_per_comment()` extracts the top 3 most frequent tokens as a comma-separated string stored in the `keyword` column. The extraction:

- Lowercases and strips URLs and punctuation
- Removes tokens shorter than 3 characters
- Filters a built-in bilingual stopword list (common English + Indonesian words)
- Returns the top-k tokens by frequency within that single comment

This is a simple local heuristic, not AI-based. It runs entirely offline with no API calls.

---

## What to Change for Common Modifications

| Goal | Where to change |
|---|---|
| Change the Instagram post scraper actor | `app.py` → `ACTOR_IG_SCRAPER` constant at the top |
| Change the TikTok video scraper actor | `app.py` → `ACTOR_TT_VIDEO` constant at the top |
| Change the TikTok comments actor | `app.py` → `ACTOR_TT_COMMENTS` constant at the top |
| Add/remove stopwords for keyword extraction | `app.py` → `STOPWORDS` set in the `CONFIG` section |
| Change how many keywords are extracted per comment | `app.py` → `keyword_per_comment(text, top_k=3)` calls in `ig_parse_comment` and `tt_parse_comment` |
| Change the date format in output | `app.py` → `format_post_date_mmddyyyy()` function |
| Add a new column to the Instagram bulk export | `app.py` → the `rows.append({...})` dict inside the Instagram bulk `for` loop in `main()` |
| Add a new column to the TikTok bulk export | `app.py` → the `rows.append({...})` dict inside the TikTok bulk `for` loop in `main()` |
| Add a new column to the Specific detail export | `app.py` → `kv1` or `kv2` dicts in the relevant platform block in `main()` |
| Change Excel column widths | `app.py` → `widths` list inside `build_excel_specific_all_text()` |
| Change app title or tagline | `app.py` → the HTML string inside `st.markdown(...)` at the top of `main()` |
| Change accent colors / button styles | `app.py` → `inject_css()` function |
| Add a new platform | Add URL regex + actor constants in `CONFIG`, add sanitize/fetch/parse functions, add a new branch in `main()` |

---

## Known Behaviors and Limitations

- **Comment scraping is optional.** Set "Number of comments to scrape" to `0` in Specific mode to skip it entirely.
- **Bulk mode does not scrape comments.** Only post-level metrics are collected in General mode.
- **Rate limits.** Apify actors can be rate-limited or fail for private/restricted accounts. The app skips failed URLs in bulk mode rather than stopping the whole run.
- **Paste-friendly URL parsing.** The textarea parser handles cases where a long URL gets line-wrapped when pasting, by treating only lines starting with `http` as new URLs and appending anything else to the previous URL.
- **Deduplication.** Bulk mode has a checkbox to de-duplicate pasted links before scraping (enabled by default).
- **Export time tracking.** Each exported file includes a `scraped_at` column (date) and `export_time` column (HH:MM:SS, local time) for auditability.
- **Filenames auto-increment.** Downloading multiple times in the same session produces `freemir_tiktok_general_info (1).xlsx`, `(2).xlsx`, etc. rather than overwriting.
