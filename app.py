import io
import re
from datetime import datetime, timezone
from collections import Counter
from typing import Any, Dict, List, Optional

import pandas as pd
import streamlit as st
from apify_client import ApifyClient

# ================= CONFIG =================
ACTOR_IG_SCRAPER = "apify/instagram-scraper"
ACTOR_IG_COMMENTS = "apify/instagram-comment-scraper"

IG_URL_RE = re.compile(r"^https:\/\/(www\.)?instagram\.com\/.+", re.IGNORECASE)

STOPWORDS = set(
    """
a an the and or but if then else for to of in on at by with from as is are was were be been being
i you he she it we they me him her us them my your his their our its this that these those
yang dan atau tapi jika maka untuk ke dari pada di sebagai adalah itu ini tersebut nya lah pun saja juga tidak bukan iya ya
""".split()
)
# ==========================================


def inject_css():
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=DM+Sans:opsz,wght@9..40,400;9..40,500;9..40,600;9..40,700&display=swap');

        [data-testid="stSidebar"] { display: none; }

        html, body, .stApp, .stApp * {
            font-family: 'DM Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
        }

        /* ---- header ---- */
        .app-header {
            text-align: center;
            padding: 2.5rem 0 0.5rem;
        }
        .app-header h1 {
            font-size: 1.85rem;
            font-weight: 700;
            color: #0f172a;
            margin: 0 0 4px;
            letter-spacing: -0.02em;
        }
        .app-header .tagline {
            font-size: 0.92rem;
            color: #64748b;
            font-weight: 400;
        }
        .accent-bar {
            width: 48px;
            height: 3px;
            border-radius: 2px;
            background: linear-gradient(90deg, #38bdf8, #4ade80);
            margin: 10px auto 0;
        }

        /* ---- divider label ---- */
        .divider {
            display: flex;
            align-items: center;
            gap: 10px;
            margin: 1.8rem 0 0.6rem;
        }
        .divider::before, .divider::after {
            content: "";
            flex: 1;
            height: 1px;
            background: #e2e8f0;
        }
        .divider span {
            font-size: 0.68rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.1em;
            color: #94a3b8;
            white-space: nowrap;
        }

        /* ---- chip ---- */
        .chip {
            display: inline-block;
            font-family: ui-monospace, SFMono-Regular, Menlo, monospace !important;
            font-size: 0.75rem;
            background: #ecfdf5;
            color: #059669;
            padding: 1px 7px;
            border-radius: 5px;
            border: 1px solid #a7f3d0;
        }

        /* ---- hint ---- */
        .hint {
            font-size: 0.78rem;
            color: #94a3b8;
            margin-top: 6px;
            line-height: 1.5;
        }

        /* ---- run button ---- */
        .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #38bdf8 0%, #4ade80 100%) !important;
            color: white !important;
            border: none !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
            font-size: 0.9rem !important;
            padding: 0.55rem 1.5rem !important;
            transition: all 0.2s ease !important;
            box-shadow: 0 2px 8px rgba(56, 189, 248, 0.2) !important;
        }
        .stButton > button[kind="primary"]:hover {
            transform: translateY(-1px) !important;
            box-shadow: 0 4px 16px rgba(56, 189, 248, 0.3) !important;
        }

        /* ---- download button ---- */
        .stDownloadButton > button {
            background: #f0fdf4 !important;
            color: #16a34a !important;
            border: 1px solid #bbf7d0 !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
            transition: all 0.15s ease !important;
        }
        .stDownloadButton > button:hover {
            background: #dcfce7 !important;
            border-color: #86efac !important;
        }

        /* ---- tabs ---- */
        .stTabs [data-baseweb="tab-list"] {
            gap: 0;
            border-bottom: 2px solid #e2e8f0;
        }
        .stTabs [data-baseweb="tab"] {
            font-weight: 500;
            font-size: 0.85rem;
            padding: 8px 20px;
            color: #64748b;
        }
        .stTabs [aria-selected="true"] {
            color: #0ea5e9 !important;
            border-bottom-color: #38bdf8 !important;
        }

        /* ---- success banner ---- */
        .done-banner {
            display: flex;
            align-items: center;
            gap: 8px;
            padding: 12px 16px;
            border-radius: 10px;
            background: #f0fdf4;
            border: 1px solid #bbf7d0;
            color: #15803d;
            font-weight: 500;
            font-size: 0.88rem;
            margin: 1rem 0;
        }

        /* ---- clean up spacing ---- */
        .block-container {
            max-width: 720px !important;
            padding-top: 1rem !important;
        }

        /* ---- footer ---- */
        .footer {
            text-align: center;
            padding: 2.5rem 0 1rem;
            font-size: 0.72rem;
            color: #cbd5e1;
            letter-spacing: 0.02em;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ---------------- generic helpers ----------------
def safe_get(d: Any, keys: List[str], default=None):
    if not isinstance(d, dict):
        return default
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return default


def safe_get_path(d: Any, paths: List[str], default=None):
    for p in paths:
        cur = d
        ok = True
        for part in p.split("."):
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            else:
                ok = False
                break
        if ok and cur is not None:
            return cur
    return default


def to_int(x) -> Optional[int]:
    try:
        if x is None or x == "":
            return None
        if isinstance(x, (int, float)):
            return int(x)
        s = re.sub(r"[^\d\-]", "", str(x))
        return int(s) if s else None
    except Exception:
        return None


def df_text(df: pd.DataFrame) -> pd.DataFrame:
    if df is None:
        return df
    if df.empty:
        return df.fillna("")
    return df.fillna("").astype(str)


def as_kv_rows_text(d: Dict[str, Any]) -> pd.DataFrame:
    return pd.DataFrame(
        [{"field": str(k), "value": "" if v is None else str(v)} for k, v in d.items()],
        columns=["field", "value"],
    )


def scraped_date_mmddyyyy() -> str:
    return datetime.now().strftime("%m/%d/%Y")


def format_post_date_mmddyyyy(raw_ts: Any) -> str:
    """
    Accepts:
    - ISO string: "2026-02-10T12:34:56.000Z" / "+00:00"
    - unix seconds int
    - unix ms int
    - numeric string seconds/ms
    Returns: "MM/DD/YYYY" or "" if unknown
    """
    if raw_ts is None or raw_ts == "":
        return ""

    try:
        # numeric
        if isinstance(raw_ts, (int, float)):
            v = int(raw_ts)
            if v > 10_000_000_000:  # ms
                v = v // 1000
            return datetime.fromtimestamp(v, tz=timezone.utc).astimezone().strftime("%m/%d/%Y")

        s = str(raw_ts).strip()

        if s.isdigit():
            v = int(s)
            if v > 10_000_000_000:
                v = v // 1000
            return datetime.fromtimestamp(v, tz=timezone.utc).astimezone().strftime("%m/%d/%Y")

        # ISO
        s = s.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        return dt.astimezone().strftime("%m/%d/%Y")
    except Exception:
        return ""


# ---------------- file name helper ((1), (2), ...) ----------------
def next_download_filename(prefix: str) -> str:
    key = f"file_counter_{prefix}"
    if key not in st.session_state:
        st.session_state[key] = 1
    n = st.session_state[key]
    st.session_state[key] += 1
    return f"{prefix} ({n}).xlsx"


# ---------------- URL sanitizer ----------------
def sanitize_ig_url(raw: str, kind: str) -> str:
    s = (raw or "").strip()
    if not s:
        raise ValueError("URL/username is empty.")

    s = "".join(ch for ch in s if ch.isprintable()).strip()
    s = s.replace("instagr.am", "instagram.com")
    s = s.replace("m.instagram.com", "instagram.com")
    s = s.replace("www.instagram.com", "instagram.com")

    if not s.startswith("http"):
        if kind == "profile":
            s = f"https://instagram.com/{s.strip('@')}/"
        else:
            s = "https://" + s

    if s.startswith("http://"):
        s = "https://" + s[len("http://") :]

    if s.startswith("https://instagram.com/"):
        s = "https://www.instagram.com/" + s[len("https://instagram.com/") :]
    else:
        s = re.sub(r"^https:\/\/[^\/]*instagram\.com\/", "https://www.instagram.com/", s)

    s = s.split("?")[0].split("#")[0]

    if kind == "profile" and not s.endswith("/"):
        s += "/"

    if not IG_URL_RE.match(s):
        raise ValueError(f"Input must be a valid IG URL. Got: {s}")

    return s


# ---------------- keyword per comment ----------------
def tokenize_for_keywords(text: str) -> List[str]:
    t = (text or "").lower()
    t = re.sub(r"http\S+|www\.\S+", " ", t)
    t = re.sub(r"[^a-z0-9_\s]", " ", t)
    return [p for p in t.split() if p and p not in STOPWORDS and len(p) >= 3]


def keyword_per_comment(text: str, top_k: int = 3) -> str:
    toks = tokenize_for_keywords(text)
    if not toks:
        return ""
    cnt = Counter(toks).most_common(top_k)
    return ", ".join([w for w, _ in cnt])


# ---------------- Apify runner ----------------
def apify_run(client: ApifyClient, actor_id: str, run_input: Dict[str, Any]) -> List[Dict[str, Any]]:
    run = client.actor(actor_id).call(run_input=run_input)
    ds = run.get("defaultDatasetId")
    if not ds:
        return []
    return client.dataset(ds).list_items(clean=True).items or []


# ---------------- Instagram fetch + parse ----------------
def ig_fetch_post(client: ApifyClient, post_url: str) -> Dict[str, Any]:
    items = apify_run(
        client,
        ACTOR_IG_SCRAPER,
        {"directUrls": [post_url], "resultsType": "posts", "resultsLimit": 1},
    )
    return items[0] if items else {}


def ig_fetch_profile_by_username(client: ApifyClient, username: str) -> Dict[str, Any]:
    prof_url = sanitize_ig_url(username, "profile")
    items = apify_run(
        client,
        ACTOR_IG_SCRAPER,
        {"directUrls": [prof_url], "resultsType": "details", "resultsLimit": 1},
    )
    return items[0] if items else {}


def ig_fetch_comments(client: ApifyClient, post_url: str, limit: int) -> List[Dict[str, Any]]:
    if limit <= 0:
        return []
    return apify_run(
        client,
        ACTOR_IG_COMMENTS,
        {"directUrls": [post_url], "resultsLimit": int(limit)},
    )


def ig_extract_owner_username(post_raw: Dict[str, Any]) -> str:
    return (
        safe_get(post_raw, ["ownerUsername", "username"], "")
        or safe_get((post_raw.get("owner") or {}), ["username"], "")
        or ""
    )


def ig_parse_profile(profile: Dict[str, Any]) -> Dict[str, Any]:
    username = safe_get(profile, ["username", "userName"], "") or ""
    url_raw = safe_get(profile, ["url"], "") or (username if username else "")
    prof_url = sanitize_ig_url(url_raw, "profile") if url_raw else ""
    return {
        "ig_username": username,
        "ig_full_name": safe_get(profile, ["fullName", "full_name", "name"], ""),
        "ig_profile_link": prof_url,
        "followers": to_int(safe_get(profile, ["followersCount", "followers"], None)),
        "following": to_int(safe_get(profile, ["followsCount", "following"], None)),
        "posts_count": to_int(safe_get(profile, ["postsCount", "posts"], None)),
        "is_verified": safe_get(profile, ["verified", "isVerified"], None),
        "is_business": safe_get(profile, ["isBusinessAccount"], None),
        "category": safe_get(profile, ["categoryName", "category"], ""),
        "external_url": safe_get(profile, ["externalUrl", "external_url", "website"], ""),
        "biography": safe_get(profile, ["biography", "bio", "description"], ""),
        "profile_pic_url": safe_get(profile, ["profilePicUrl", "profile_pic_url"], ""),
    }


def ig_parse_post(post: Dict[str, Any]) -> Dict[str, Any]:
    caption = safe_get(post, ["caption", "text", "title"], "") or ""

    hashtags = safe_get(post, ["hashtags"], None)
    if not isinstance(hashtags, list) or not hashtags:
        hashtags = list(dict.fromkeys(re.findall(r"#([A-Za-z0-9_\.]+)", caption)))

    mentions = safe_get(post, ["mentions"], None)
    if not isinstance(mentions, list) or not mentions:
        mentions = list(dict.fromkeys(re.findall(r"@([A-Za-z0-9_\.]+)", caption)))

    video_duration = safe_get(post, ["videoDuration", "duration", "video_duration"], None)
    video_play_count = safe_get(post, ["videoPlayCount", "playCount", "plays"], None)
    video_view_count = safe_get(post, ["videoViewCount", "viewCount", "views"], None)

    raw_ts = safe_get(post, ["timestamp", "takenAtTimestamp", "takenAt"], "")
    post_date = format_post_date_mmddyyyy(raw_ts)

    return {
        "post_link": safe_get(post, ["url", "postUrl", "link"], ""),
        "type": safe_get(post, ["type", "mediaType", "productType"], ""),
        "timestamp": raw_ts,
        "post_date": post_date,
        "caption": caption,
        "likes": to_int(safe_get(post, ["likesCount", "likes"], None)),
        "comment_count": to_int(safe_get(post, ["commentsCount", "comments"], None)),
        "hashtags_all": ", ".join(hashtags),
        "mentions_all": ", ".join(mentions),
        "video_duration_sec": to_int(video_duration),
        "Video Play Count": to_int(video_play_count),
        "Video View Count": to_int(video_view_count),
        "display_url": safe_get(post, ["displayUrl", "display_url"], ""),
    }


def ig_parse_comment(item: Dict[str, Any]) -> Dict[str, Any]:
    text = safe_get(item, ["text", "comment", "body"], "") or ""
    username = safe_get(item, ["ownerUsername", "username"], "") or ""
    profile_url = safe_get(item, ["ownerProfileUrl", "profileUrl", "profile_url"], "") or (
        sanitize_ig_url(username, "profile") if username else ""
    )
    return {
        "username": username,
        "profile_url": profile_url,
        "text": text,
        "likes": to_int(safe_get(item, ["likesCount", "likes"], None)),
        "keyword": keyword_per_comment(text, top_k=3),
        "timestamp": safe_get(item, ["timestamp", "createdAt", "created_at"], ""),
    }


# ---------------- Excel builders (ALL TEXT) ----------------
def build_excel_specific_all_text(kv1: Dict[str, Any], kv2: Dict[str, Any], comments_df: pd.DataFrame) -> bytes:
    out = io.BytesIO()
    with pd.ExcelWriter(out, engine="xlsxwriter") as writer:
        wb = writer.book
        fmt_text = wb.add_format({"num_format": "@"})

        df1 = df_text(as_kv_rows_text(kv1))
        df2 = df_text(as_kv_rows_text(kv2))
        df3 = df_text(comments_df)

        df1.to_excel(writer, index=False, sheet_name="01_general")
        df2.to_excel(writer, index=False, sheet_name="02_post")
        df3.to_excel(writer, index=False, sheet_name="03_comments")

        ws1 = writer.sheets["01_general"]
        ws1.freeze_panes(1, 0)
        ws1.set_column(0, 0, 26, fmt_text)
        ws1.set_column(1, 1, 90, fmt_text)

        ws2 = writer.sheets["02_post"]
        ws2.freeze_panes(1, 0)
        ws2.set_column(0, 0, 26, fmt_text)
        ws2.set_column(1, 1, 90, fmt_text)

        ws3 = writer.sheets["03_comments"]
        ws3.freeze_panes(1, 0)
        widths = [22, 55, 70, 10, 28, 22]
        for i, w in enumerate(widths):
            ws3.set_column(i, i, w, fmt_text)

    return out.getvalue()


def build_excel_general_ig_all_text(rows: List[Dict[str, Any]]) -> bytes:
    out = io.BytesIO()
    with pd.ExcelWriter(out, engine="xlsxwriter") as writer:
        wb = writer.book
        fmt_text = wb.add_format({"num_format": "@"})

        df = df_text(
            pd.DataFrame(
                rows,
                columns=[
                    "boost_type",
                    "account_name",
                    "username",
                    "post_date",
                    "post_link",
                    "Video Play Count",
                    "Video View Count",
                    "likes",
                    "comment_count",
                    "hashtags_all",
                    "video_duration_sec",
                    "scraped_at",
                ],
            )
        )

        df.to_excel(writer, index=False, sheet_name="general")

        ws = writer.sheets["general"]
        ws.freeze_panes(1, 0)
        for i in range(len(df.columns)):
            ws.set_column(i, i, 34, fmt_text)

    return out.getvalue()


# ---------------- App ----------------
def main():
    st.set_page_config(page_title="Freemir IG Scraper", page_icon="📥", layout="centered")
    inject_css()

    # ── Header ──
    st.markdown(
        """
        <div class="app-header">
            <h1>📥 Freemir IG Scraper</h1>
            <div class="tagline">Instagram data via Apify — exported as Excel</div>
            <div class="accent-bar"></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Authentication ──
    st.markdown('<div class="divider"><span>Authentication</span></div>', unsafe_allow_html=True)
    token = st.text_input("Apify API Token", type="password", placeholder="apify_api_...")

    # ── Mode ──
    st.markdown('<div class="divider"><span>Scraping Mode</span></div>', unsafe_allow_html=True)
    mode = st.radio("Mode", ["Specific (detail)", "General (bulk IG only)"], horizontal=True)
    st.markdown(
        '<div class="hint">Uses <span class="chip">directUrls</span> — pass full IG URLs like '
        '<span class="chip">https://www.instagram.com/p/xxxx/</span></div>',
        unsafe_allow_html=True,
    )

    client = ApifyClient(token) if token else None

    # ==========================
    # SPECIFIC (DETAIL)
    # ==========================
    if mode.startswith("Specific"):
        st.markdown('<div class="divider"><span>Post Details</span></div>', unsafe_allow_html=True)
        raw_url = st.text_input("Instagram post URL", value="https://www.instagram.com/p/DSr6qAqEXvt/")
        comments_wanted = st.number_input("Number of comments to scrape", min_value=0, max_value=20000, value=0, step=10)
        run = st.button("🚀 Run", type="primary", use_container_width=True)

        if not run:
            st.stop()

        if not token or not client:
            st.error("Please enter your Apify API token first.")
            st.stop()

        try:
            post_url = sanitize_ig_url(raw_url, "post")
        except ValueError as e:
            st.error(str(e))
            st.stop()

        scraped_at = scraped_date_mmddyyyy()

        with st.spinner("Scraping post + profile…"):
            post_raw = ig_fetch_post(client, post_url)
            if not post_raw:
                st.error("Failed to fetch post (it may be private, restricted, or rate-limited).")
                st.stop()

            post_parsed = ig_parse_post(post_raw)
            owner_username = ig_extract_owner_username(post_raw)

            profile_info: Dict[str, Any] = {}
            if owner_username:
                prof_raw = ig_fetch_profile_by_username(client, owner_username)
                if prof_raw:
                    profile_info = ig_parse_profile(prof_raw)

        comment_items: List[Dict[str, Any]] = []
        if int(comments_wanted) > 0:
            with st.spinner(f"Scraping comments (up to {int(comments_wanted)})…"):
                comment_items = ig_fetch_comments(client, post_url, int(comments_wanted))

        comments_df = pd.DataFrame([ig_parse_comment(x) for x in comment_items])
        if comments_df.empty:
            comments_df = pd.DataFrame(columns=["username", "profile_url", "text", "likes", "keyword", "timestamp"])

        kv1 = {
            "post_link": post_url,
            "ig_username": profile_info.get("ig_username") or owner_username,
            "ig_full_name": profile_info.get("ig_full_name", ""),
            "ig_profile_link": profile_info.get("ig_profile_link")
            or (sanitize_ig_url(owner_username, "profile") if owner_username else ""),
            "followers": profile_info.get("followers"),
            "following": profile_info.get("following"),
            "posts_count": profile_info.get("posts_count"),
            "is_verified": profile_info.get("is_verified"),
            "is_business": profile_info.get("is_business"),
            "category": profile_info.get("category"),
            "external_url": profile_info.get("external_url"),
            "scraped_at": scraped_at,
        }

        kv2 = {
            "post_date": post_parsed.get("post_date", ""),
            "caption": post_parsed.get("caption"),
            "type": post_parsed.get("type"),
            "timestamp": post_parsed.get("timestamp"),
            "likes": post_parsed.get("likes"),
            "comment_count": post_parsed.get("comment_count"),
            "hashtags_all": post_parsed.get("hashtags_all"),
            "mentions_all": post_parsed.get("mentions_all"),
            "video_duration_sec": post_parsed.get("video_duration_sec"),
            "Video Play Count": post_parsed.get("Video Play Count"),
            "Video View Count": post_parsed.get("Video View Count"),
            "display_url": post_parsed.get("display_url"),
        }

        xlsx_bytes = build_excel_specific_all_text(kv1, kv2, comments_df)

        st.markdown('<div class="done-banner">✅ Scraping complete — data is ready.</div>', unsafe_allow_html=True)

        tab1, tab2, tab3 = st.tabs(["General", "Post", "Comments"])
        with tab1:
            st.dataframe(df_text(as_kv_rows_text(kv1)), use_container_width=True, height=380)
        with tab2:
            st.dataframe(df_text(as_kv_rows_text(kv2)), use_container_width=True, height=380)
        with tab3:
            st.dataframe(df_text(comments_df), use_container_width=True, height=450)

        file_name = next_download_filename("freemir_ig_specific_info")
        st.download_button(
            "⬇️ Download Excel",
            data=xlsx_bytes,
            file_name=file_name,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
        st.stop()

    # ==========================
    # GENERAL (BULK IG ONLY) + RADIO BOOST TYPE
    # ==========================
    st.markdown('<div class="divider"><span>Bulk Links</span></div>', unsafe_allow_html=True)

    boost_type = st.radio("Boost type", ["boosted", "not_boosted"], horizontal=True)

    links = st.text_area(
        "Paste Instagram links — one per line",
        placeholder="https://www.instagram.com/p/xxxx/\nhttps://www.instagram.com/reel/yyyy/\n...",
        height=180,
    )

    run = st.button("🚀 Run", type="primary", use_container_width=True, disabled=not bool((links or "").strip()))
    st.markdown(
        '<div class="hint">Output: boost_type, account_name, username, post_date, post_link, play/view counts, likes, comments, hashtags, duration, scraped_at.</div>',
        unsafe_allow_html=True,
    )

    if not run:
        st.stop()

    if not token or not client:
        st.error("Please enter your Apify API token first.")
        st.stop()

    lines = [x.strip() for x in (links or "").splitlines() if x.strip()]
    scraped_at = scraped_date_mmddyyyy()

    rows: List[Dict[str, Any]] = []

    with st.spinner(f"Scraping {len(lines)} link(s)…"):
        for raw in lines:
            try:
                post_url = sanitize_ig_url(raw, "post")
            except Exception:
                continue

            post_raw = ig_fetch_post(client, post_url)
            if not post_raw:
                continue

            owner_username = ig_extract_owner_username(post_raw)
            owner_full = safe_get_path(post_raw, ["owner.fullName", "ownerFullName", "fullName"], "") or ""

            # NEW: post_date (MM/DD/YYYY)
            raw_ts = safe_get(post_raw, ["timestamp", "takenAtTimestamp", "takenAt"], "")
            post_date = format_post_date_mmddyyyy(raw_ts)

            play_count = to_int(safe_get(post_raw, ["videoPlayCount", "playCount", "plays"], None))
            view_count = to_int(safe_get(post_raw, ["videoViewCount", "viewCount", "views"], None))

            likes = to_int(safe_get(post_raw, ["likesCount", "likes"], None))
            comment_count = to_int(safe_get(post_raw, ["commentsCount", "comments"], None))

            caption = safe_get(post_raw, ["caption", "text", "title"], "") or ""
            hashtags = safe_get(post_raw, ["hashtags"], None)
            if not isinstance(hashtags, list) or not hashtags:
                hashtags = list(dict.fromkeys(re.findall(r"#([A-Za-z0-9_\.]+)", caption)))

            video_duration_sec = to_int(safe_get(post_raw, ["videoDuration", "duration", "video_duration"], None))

            rows.append(
                {
                    "boost_type": boost_type,
                    "account_name": "" if owner_full is None else str(owner_full),
                    "username": "" if owner_username is None else str(owner_username),
                    "post_date": "" if not post_date else str(post_date),
                    "post_link": str(post_url),
                    "Video Play Count": "" if play_count is None else str(play_count),
                    "Video View Count": "" if view_count is None else str(view_count),
                    "likes": "" if likes is None else str(likes),
                    "comment_count": "" if comment_count is None else str(comment_count),
                    "hashtags_all": ", ".join(hashtags) if isinstance(hashtags, list) else str(hashtags or ""),
                    "video_duration_sec": "" if video_duration_sec is None else str(video_duration_sec),
                    "scraped_at": scraped_at,
                }
            )

    if not rows:
        st.error("No data was scraped — please check the links, account privacy, or rate limits.")
        st.stop()

    xlsx_bytes = build_excel_general_ig_all_text(rows)

    st.markdown('<div class="done-banner">✅ Scraping complete — data is ready.</div>', unsafe_allow_html=True)
    st.dataframe(df_text(pd.DataFrame(rows)), use_container_width=True, height=420)

    file_name = next_download_filename("freemir_ig_general_info")
    st.download_button(
        "⬇️ Download Excel",
        data=xlsx_bytes,
        file_name=file_name,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )

    st.markdown('<div class="footer">Powered by Apify · Freemir</div>', unsafe_allow_html=True)


if __name__ == "__main__":
    main()