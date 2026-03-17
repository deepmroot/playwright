from html.parser import HTMLParser
from pathlib import Path

from fb_extract import (
    clean_text,
    ensure_required_fields,
    extract_post_id_from_url,
    extract_post_id_from_urls,
    extract_structured_lead_fields,
    normalize_facebook_url,
    select_best_post_url,
)
from utils import extract_phone_numbers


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


def test_ensure_required_fields_derives_post_id_when_missing():
    post = {
        "author": "Test User",
        "author_url": None,
        "timestamp": "2d",
        "post_id": None,
        "post_url": None,
        "text": "Hello from derived post",
        "raw_text": "Hello from derived post",
        "clean_text": "Hello from derived post",
    }
    filled = ensure_required_fields(post, group_id="462667276465477", fill_value="(missing)")
    assert filled["post_id"].startswith("derived_")
    assert "post_id=derived_" in filled["post_url"]


def test_ensure_required_fields_rejects_garbled_author():
    post = {
        "author": "s o t p n e r",
        "author_url": None,
        "timestamp": None,
        "post_id": "999",
        "post_url": None,
        "text": "Valid post text",
        "raw_text": "Valid post text",
        "clean_text": "Valid post text",
    }
    filled = ensure_required_fields(post, group_id="462667276465477", fill_value="(missing)")
    assert filled["author"] == "(missing)"


def test_ensure_required_fields_rejects_garbled_timestamp():
    post = {
        "author": "Valid Author",
        "author_url": None,
        "timestamp": "o t e s t i n g h r s d a y",
        "post_id": "999",
        "post_url": None,
        "text": "Valid post text",
        "raw_text": "Valid post text",
        "clean_text": "Valid post text",
    }
    filled = ensure_required_fields(post, group_id="462667276465477", fill_value="(missing)")
    assert filled["timestamp"] == "(missing)"


def test_extract_phone_numbers_supports_spaced_international_numbers():
    text = "CONTACT US ON WHATSAPP: +971 54 516 6466 Contact No. 9467554815"
    assert extract_phone_numbers(text, None) == ['+971545166466', '9467554815']



def test_extract_structured_lead_fields_for_contact_heavy_post():
    post = {
        "author": "FarmVolt Switchgear",
        "timestamp": "19m",
        "post_id": "1234567890",
        "phone_numbers": ['8460046383', '+971545166466'],
        "raw_text": "FarmVolt Switchgear AHMEDABAD (GUJARAT) CONTACT : 8460046383 Whatsapp : https://wa.me/918460046383 E-mail : farmvoltswitchgear@gmail.com ONLY DEALERS / WHOLESALERS INQUIRY WILL BE PREFERRED our Own Water Purifier's Pump Domestic & Commercial RO System's Pump Available.",
        "text": "FarmVolt Switchgear AHMEDABAD (GUJARAT) CONTACT : 8460046383 Whatsapp : https://wa.me/918460046383 E-mail : farmvoltswitchgear@gmail.com ONLY DEALERS / WHOLESALERS INQUIRY WILL BE PREFERRED our Own Water Purifier's Pump Domestic & Commercial RO System's Pump Available.",
        "clean_text": "FarmVolt Switchgear AHMEDABAD (GUJARAT) CONTACT : 8460046383 Whatsapp : https://wa.me/918460046383 E-mail : farmvoltswitchgear@gmail.com ONLY DEALERS / WHOLESALERS INQUIRY WILL BE PREFERRED our Own Water Purifier's Pump Domestic & Commercial RO System's Pump Available.",
    }

    structured = extract_structured_lead_fields(post)

    assert structured["company_or_brand"] == "FarmVolt Switchgear"
    assert structured["location_text"] == "AHMEDABAD (GUJARAT)"
    assert structured["phone_numbers_normalized"] == ['8460046383', '+971545166466']
    assert structured["whatsapp_links"] == ['https://wa.me/918460046383']
    assert structured["email_addresses"] == ['farmvoltswitchgear@gmail.com']
    assert "ONLY DEALERS / WHOLESALERS INQUIRY WILL BE PREFERRED" in structured["dealer_wholesaler_note"]
    assert structured["extraction_confidence"] in {'high', 'medium'}
