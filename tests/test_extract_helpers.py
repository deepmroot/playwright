from html.parser import HTMLParser
from pathlib import Path

from fb_extract import (
    clean_text,
    ensure_required_fields,
    extract_post_id_from_url,
    extract_post_id_from_urls,
    normalize_facebook_url,
    select_best_post_url,
)


class HrefParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        attr_map = dict(attrs)
        href = attr_map.get("href")
        if href:
            self.hrefs.append(href)


def test_extract_post_id_from_url_patterns():
    assert extract_post_id_from_url("https://www.facebook.com/permalink.php?story_fbid=123&id=999") == "123"
    assert extract_post_id_from_url("/groups/462667276465477/permalink/987654321/") == "987654321"
    assert extract_post_id_from_url("https://www.facebook.com/groups/1/posts/555666777/") == "555666777"
    assert extract_post_id_from_url("https://www.facebook.com/photo/?fbid=111&set=pcb.222") == "222"
    assert extract_post_id_from_url("https://l.facebook.com/l.php?u=https://x&source_id=444") == "444"


def test_extract_post_id_from_urls_fixture():
    fixture = Path(__file__).resolve().parent / "fixtures" / "post_links.html"
    parser = HrefParser()
    parser.feed(fixture.read_text(encoding="utf-8"))
    assert extract_post_id_from_urls(parser.hrefs) == "555"


def test_select_best_post_url():
    hrefs = [
        "/groups/462667276465477/permalink/333/",
        "https://www.facebook.com/permalink.php?story_fbid=555&id=462667276465477",
        "https://www.facebook.com/photo/?fbid=111&set=pcb.222",
        "https://l.facebook.com/l.php?u=https://x&source_id=444",
    ]
    assert select_best_post_url(hrefs) == "https://www.facebook.com/permalink.php?story_fbid=555&id=462667276465477"


def test_normalize_facebook_url():
    assert normalize_facebook_url("/groups/1/permalink/2/") == "https://www.facebook.com/groups/1/permalink/2/"
    assert normalize_facebook_url("https://www.facebook.com/groups/1/") == "https://www.facebook.com/groups/1/"
    assert normalize_facebook_url("facebook.com/groups/1") == "https://facebook.com/groups/1"
    assert normalize_facebook_url("#") is None
    assert normalize_facebook_url("?") is None


def test_clean_text_removes_noise():
    raw = "Facebook\nLike\nA\n\nHello world\nComment\nShare\nWrite a public comment…"
    assert clean_text(raw) == "Hello world"


def test_ensure_required_fields_fills_missing():
    post = {
        "author": None,
        "author_url": "/profile.php?id=123",
        "timestamp": None,
        "post_id": "999",
        "post_url": None,
        "text": None,
        "raw_text": "Hello from post",
        "clean_text": None,
    }
    filled = ensure_required_fields(post, group_id="462667276465477")
    assert filled["author"] is not None
    assert filled["timestamp"] is not None
    assert filled["post_url"].endswith("/groups/462667276465477/permalink/999/")
    assert filled["text"] == "Hello from post"
    assert filled["clean_text"] == "Hello from post"
    assert filled["author_url"].startswith("https://www.facebook.com/")
