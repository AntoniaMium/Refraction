# bubble_analyzer.py
#
# Reads ig.txt.html (downloaded by auto_fetch_firefox.py),
# extracts Instagram posts, sends captions to the local FastAPI server,
# and stores ONLY the server-decided category + sentiment + BOTH scores.
#
# GUARANTEE:
# - bubble_latest.json will ALWAYS contain exactly 4 records.
# - If fewer than 4 real posts are found in the HTML snapshot, the rest are padded with placeholders.

from bs4 import BeautifulSoup
import html as htmlmod
import json
import requests
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# ---- FILE YOU DOWNLOADED FROM INSTAGRAM ----
HTML_FILE = "ig.txt.html"

# ---- FASTAPI SERVER ----
SERVER_BASE = "http://YOUR_NETWORK_IP:8000"
API_CLASSIFY_URL = f"{SERVER_BASE}/classify"
API_ANALYZE_URL  = f"{SERVER_BASE}/analyze"   # NEW: tone endpoint


def load_json_roots_from_html(path: str) -> List[Dict[str, Any]]:
    raw_html = Path(path).read_text(encoding="utf-8", errors="ignore")
    unescaped = htmlmod.unescape(raw_html)
    soup = BeautifulSoup(unescaped, "html.parser")

    roots: List[Dict[str, Any]] = []

    for script in soup.find_all("script"):
        txt = script.get_text()
        if "XDTFeedItem" not in txt:
            continue

        start = txt.find("{")
        end = txt.rfind("}")
        if start == -1 or end == -1:
            continue

        try:
            data = json.loads(txt[start:end + 1])
            if isinstance(data, dict):
                roots.append(data)
        except json.JSONDecodeError:
            continue

    return roots


def collect_feed_items(json_roots: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []

    def walk(o: Any):
        if isinstance(o, dict):
            if o.get("__typename") == "XDTFeedItem":
                items.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    for root in json_roots:
        walk(root)

    return items


def find_media(obj: Any) -> Optional[Dict[str, Any]]:
    if isinstance(obj, dict):
        if "user" in obj and ("caption" in obj or "code" in obj or "shortcode" in obj):
            return obj
        for v in obj.values():
            res = find_media(v)
            if res:
                return res
    elif isinstance(obj, list):
        for v in obj:
            res = find_media(v)
            if res:
                return res
    return None


def extract_post_info(node: Dict[str, Any]) -> Dict[str, Any]:
    media = find_media(node)

    username = None
    caption = None
    image_url = None
    shortcode = None
    permalink = None
    is_following = False

    if isinstance(media, dict):
        user = media.get("user") or {}
        if isinstance(user, dict):
            username = user.get("username")
            fs = user.get("friendship_status") or {}
            if isinstance(fs, dict):
                is_following = bool(fs.get("following") or fs.get("is_following"))

        cap = media.get("caption")
        if isinstance(cap, dict):
            caption = cap.get("text")
        elif isinstance(cap, str):
            caption = cap

        img = media.get("image_versions2", {}).get("candidates", [])
        if img:
            image_url = img[0].get("url")

        sc = media.get("code") or media.get("shortcode")
        if sc:
            shortcode = sc
            permalink = f"https://www.instagram.com/p/{sc}/"

    source_kind = "followed_user" if is_following else "algorithmic"

    return {
        "username": username,
        "caption": caption,
        "image_url": image_url,
        "shortcode": shortcode,
        "permalink": permalink,
        "source_kind": source_kind,
    }


def is_real_post(post: Dict[str, Any]) -> bool:
    # Keep only items that look like real posts (have an identifier / URL)
    return bool(post.get("shortcode") or post.get("permalink"))


def classify_with_server(caption: Optional[str]) -> Dict[str, Any]:
    """
    Calls /classify endpoint:
    returns { category, sentiment, sentiment_strength, world_impact_score, ... }
    """
    text = "" if caption is None else str(caption)
    try:
        r = requests.post(API_CLASSIFY_URL, json={"text": text}, timeout=90)
        r.raise_for_status()
        return r.json()
    except Exception:
        return {
            "category": "not_enough_information",
            "sentiment": "neutral",
            "sentiment_strength": 0.0,
            "world_impact_score": 0.0,
        }


def tone_with_server(caption: Optional[str]) -> float:
    """
    Calls /analyze endpoint:
    returns { tone_score: number }
    """
    text = "" if caption is None else str(caption)
    try:
        r = requests.post(API_ANALYZE_URL, json={"text": text}, timeout=60)
        r.raise_for_status()
        data = r.json()
        return float(data.get("tone_score", 0.0))
    except Exception:
        return 0.0


def make_placeholder_ig() -> Dict[str, Any]:
    return {
        "username": None,
        "shortcode": None,
        "permalink": None,
        "image_url": None,
        "caption": None,
        "source_kind": "algorithmic",
        "content_kind": "not_enough_information",

        # original fields
        "sentiment_label": "neutral",
        "sentiment_score": 0.0,

        # NEW fields
        "tone_score": 0.0,
        "world_impact_score": 0.0,
    }


def main():
    if not Path(HTML_FILE).exists():
        print(f"❌ Missing {HTML_FILE}")
        return

    run_timestamp = datetime.now().isoformat(timespec="seconds")

    roots = load_json_roots_from_html(HTML_FILE)
    nodes = collect_feed_items(roots)

    records: List[Dict[str, Any]] = []

    # ---- Terminal header ----
    print("\nUSERNAME                  | SOURCE_KIND    | CATEGORY                 | OVERALL          | WORLD   | TONE")
    print("-" * 110)

    # ---- Pick up to 4 UNIQUE real posts ----
    seen = set()
    picked_posts: List[Dict[str, Any]] = []

    for node in nodes:
        post = extract_post_info(node)

        if not is_real_post(post):
            continue

        key = post.get("shortcode") or post.get("permalink")
        if not key:
            continue

        if key in seen:
            continue

        seen.add(key)
        picked_posts.append(post)

        if len(picked_posts) >= 4:
            break

    # ---- Classify picked posts ----
    for post in picked_posts:
        cls = classify_with_server(post["caption"])
        tone = tone_with_server(post["caption"])

        ig = {
            "username": post["username"],
            "shortcode": post["shortcode"],
            "permalink": post["permalink"],
            "image_url": post["image_url"],
            "caption": post["caption"].strip() if post["caption"] else None,

            "source_kind": post["source_kind"],
            "content_kind": cls.get("category"),

            # original (overall)
            "sentiment_label": cls.get("sentiment"),
            "sentiment_score": cls.get("sentiment_strength"),

            # NEW
            "world_impact_score": cls.get("world_impact_score", 0.0),
            "tone_score": tone,
        }

        # ---- Terminal output ----
        print(
            f"{(ig['username'] or '[no user]'):<25} | "
            f"{ig['source_kind']:<14} | "
            f"{(ig['content_kind'] or 'unknown'):<24} | "
            f"{(ig['sentiment_label'] or 'neutral'):<14} ({float(ig['sentiment_score'] or 0.0):+.2f}) | "
            f"{float(ig['world_impact_score'] or 0.0):+.2f} | "
            f"{float(ig['tone_score'] or 0.0):+.2f}"
        )

        records.append({
            "run_timestamp": run_timestamp,
            "ig": ig,
            "world": {
                "ai_open_web": None,
                "trusted_media": None,
                "institutions_academia": None,
                "world_summary": None,
            }
        })

    # ---- Pad so output is ALWAYS exactly 4 records ----
    while len(records) < 4:
        ig = make_placeholder_ig()
        print(
            f"{'[placeholder]':<25} | "
            f"{ig['source_kind']:<14} | "
            f"{ig['content_kind']:<24} | "
            f"{ig['sentiment_label']:<14} ({ig['sentiment_score']:+.2f}) | "
            f"{ig['world_impact_score']:+.2f} | "
            f"{ig['tone_score']:+.2f}"
        )
        records.append({
            "run_timestamp": run_timestamp,
            "ig": ig,
            "world": {
                "ai_open_web": None,
                "trusted_media": None,
                "institutions_academia": None,
                "world_summary": None,
            }
        })

    # ---- Save ----
    with open("bubble_latest.json", "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    with open("bubble_history.jsonl", "a", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"\n✅ Saved {len(records)} posts\n")


if __name__ == "__main__":
    main()
