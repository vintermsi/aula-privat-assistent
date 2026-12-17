import datetime

from aula.models import MessageThread, Post

from aula_privat.privacy import FilterReport, clean, scrub_text


def test_contact_details_are_removed_from_text():
    text = "Ring 12 34 56 78 eller 87654321, +45 22334455, skriv til lærer@skole.dk. CPR 010203-1234"
    report = FilterReport()
    out = scrub_text(text, report)
    assert "12 34 56 78" not in out
    assert "87654321" not in out
    assert "22334455" not in out
    assert "lærer@skole.dk" not in out
    assert "010203-1234" not in out
    assert report.kontaktoplysninger_fjernet == 5


def test_dates_and_times_are_left_alone():
    text = "Mødet er 2026-12-18 kl. 08:15-09:30 i lokale 12. Uge 51, 30 elever."
    assert scrub_text(text) == text


def test_sensitive_threads_are_dropped_and_counted():
    threads = [
        MessageThread(thread_id="1", subject="Juleklip"),
        MessageThread(thread_id="2", subject="Om Emmas trivsel", is_sensitive=True),
    ]
    report = FilterReport()
    out = clean(threads, report)
    assert [t["subject"] for t in out] == ["Juleklip"]
    assert out[0]["thread_id"] == "1"
    assert "web_url" not in out[0]
    assert report.folsomme_udeladt == 1
    assert report.as_note() == {"folsomme_elementer_udeladt": 1}


def test_ids_links_and_contact_fields_are_dropped():
    data = {
        "id": 7,
        "child_id": 3,
        "thread_id": "abc",
        "name": "Emma",
        "email": "far@example.com",
        "mobile_phone": "12345678",
        "address": "Vejen 1",
        "profile_picture": "https://x/y.jpg",
        "web_url": "https://www.aula.dk/x",
        "can_current_user_delete": True,
        "nested": {"user_id": "x", "title": "Tur"},
    }
    assert clean(data) == {"thread_id": "abc", "name": "Emma", "nested": {"title": "Tur"}}


def test_post_html_becomes_text_and_attachments_become_names():
    post = Post.from_dict(
        {
            "id": 1,
            "title": "Juletur",
            "content": {"html": "<p>Husk madpakke. Ring på <b>11223344</b>.</p>"},
            "timestamp": "2026-12-16T10:00:00+01:00",
            "ownerProfile": {
                "id": 9,
                "profileId": 99,
                "firstName": "Lone",
                "lastName": "Lærer",
                "fullName": "Lone Lærer",
                "shortName": "LL",
                "role": "employee",
                "institutionName": "Skolen",
                "profilePicture": {"url": "https://x"},
            },
            "attachments": [],
        }
    )
    out = clean(post)
    assert out["title"] == "Juletur"
    assert "Husk madpakke" in out["content"]
    assert "11223344" not in out["content"]
    assert out["owner"]["full_name"] == "Lone Lærer"
    assert "profile_picture" not in out["owner"]
    assert "content_html" not in out
    assert out["timestamp"].startswith("2026-12-16")


def test_datetimes_become_text():
    assert clean({"start": datetime.date(2026, 12, 18)}) == {"start": "2026-12-18"}


def test_long_text_is_shortened():
    out = scrub_text("a" * 5000)
    assert len(out) < 3100
    assert out.endswith("[forkortet]")


def test_child_ids_become_names():
    event = {"title": "Tur", "belongs_to": 1, "belongs_to_profiles": [1, 2, 99]}
    out = clean(event, child_names={1: "Emma", 2: "Oliver"})
    assert out == {"title": "Tur", "barn": "Emma", "boern": ["Emma", "Oliver"]}
    assert clean(event) == {"title": "Tur"}
