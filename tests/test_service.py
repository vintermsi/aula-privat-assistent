import asyncio
import datetime
import json
from unittest.mock import AsyncMock, MagicMock
from zoneinfo import ZoneInfo

import pytest
from aula import AulaLoginRequiredError
from aula.models import CalendarEvent, Child, Message, MessageThread, MUTask, Post, Profile
from mcp import Client

from aula_privat.server import build_server
from aula_privat.service import AulaService, UserFacingError, select_children
from aula_privat.settings import Settings, save_settings

TZ = ZoneInfo("Europe/Copenhagen")


def _child(child_id, name):
    return Child(
        id=child_id,
        profile_id=child_id + 1000,
        name=name,
        institution_name="Byskolen",
        profile_picture="https://billede",
        user_id=f"uni{child_id}",
        institution_code="123",
    )


CHILDREN = [_child(1, "Emma Hansen"), _child(2, "Oliver Hansen")]


def _client():
    today = datetime.datetime.now(TZ).replace(hour=8, minute=0, second=0, microsecond=0)
    client = MagicMock()
    client.get_profile = AsyncMock(
        return_value=Profile(
            profile_id=1, display_name="Forælder", children=CHILDREN, institution_profile_ids=[1, 2, 50]
        )
    )
    client.get_presence_templates = AsyncMock(return_value=[])
    client.get_daily_overview = AsyncMock(return_value=None)
    client.get_calendar_events = AsyncMock(
        return_value=[
            CalendarEvent(
                id=1,
                title="Juleklip",
                start_datetime=today,
                end_datetime=today.replace(hour=10),
                teacher_name="Lone",
                has_substitute=False,
                substitute_name=None,
                location="Klasse 2A",
                belongs_to=1,
            )
        ]
    )
    client.get_profile_context = AsyncMock(return_value={"data": {"userId": "guardian"}})
    client.get_widgets = AsyncMock(return_value=[MagicMock(widget_id="0030")])
    client.widgets = MagicMock()
    client.widgets.get_mu_tasks = AsyncMock(
        return_value=[
            MUTask(
                id="t1",
                title="Læs side 10-12",
                task_type="opgave",
                due_date=today,
                weekday="",
                week_number=51,
                is_completed=False,
                student_name="Emma",
                unilogin="uni1",
                url="https://mu",
            )
        ]
    )
    client.get_message_threads = AsyncMock(
        return_value=[
            MessageThread(thread_id="10", subject="Husk nissehuer", is_read=False),
            MessageThread(thread_id="11", subject="Om Emmas trivsel", is_read=False, is_sensitive=True),
        ]
    )
    client.get_messages_for_thread = AsyncMock(
        return_value=[
            Message(
                id="m1",
                content_html="<p>Ring til mig på 12345678</p>",
                sender_name="Lone Lærer",
            )
        ]
    )
    client.get_posts = AsyncMock(
        return_value=[
            Post.from_dict(
                {
                    "id": 5,
                    "title": "Julefest",
                    "content": {"html": "<p>Tilmelding senest fredag til fest@skole.dk</p>"},
                    "ownerProfile": {"id": 9, "profileId": 99, "fullName": "Skolen"},
                }
            )
        ]
    )
    client.close = AsyncMock()
    return client


def _service(beskeder: bool):
    service = AulaService(Settings(mitid_username="test", beskeder=beskeder))
    client = _client()
    service._get_client = AsyncMock(return_value=client)
    return service, client


def run(coro):
    return asyncio.run(coro)


def test_select_children_by_first_name():
    assert [c.name for c in select_children(CHILDREN, "emma")] == ["Emma Hansen"]
    assert len(select_children(CHILDREN, None)) == 2
    with pytest.raises(UserFacingError, match="Emma Hansen, Oliver Hansen"):
        select_children(CHILDREN, "Ida")


def test_daily_overview_without_messages_only_counts_them():
    service, _ = _service(beskeder=False)
    out = run(service.dagsoverblik("i dag", None))
    text = json.dumps(out, ensure_ascii=False)
    assert out["dag"].startswith("i dag")
    assert out["antal_ulaeste_beskeder"] == 2
    assert "nissehuer" not in text and "trivsel" not in text
    assert "Juleklip" in text
    assert "Læs side 10-12" in text
    assert "uni1" not in text and "https://" not in text


def test_daily_overview_with_messages_hides_sensitive_threads():
    service, _ = _service(beskeder=True)
    out = run(service.dagsoverblik(None, "Emma"))
    text = json.dumps(out, ensure_ascii=False)
    assert "nissehuer" in text
    assert "trivsel" not in text
    assert out["privatlivsfilter"]["folsomme_elementer_udeladt"] == 1


def test_weekly_overview():
    service, client = _service(beskeder=False)
    out = run(service.ugeoverblik("næste uge", None))
    assert out["uge"].count("-W") == 1
    assert "mu_tasks" in out
    client.get_calendar_events.assert_awaited()


def test_posts_are_cleaned():
    service, client = _service(beskeder=False)
    out = run(service.opslag(5, None))
    assert out["opslag"][0]["title"] == "Julefest"
    assert "fest@skole.dk" not in out["opslag"][0]["content"]
    client.get_posts.assert_awaited_with(institution_profile_ids=[1, 2, 50], page=1, limit=5)


def test_messages_tools_refuse_when_switched_off():
    service, _ = _service(beskeder=False)
    with pytest.raises(UserFacingError, match="slået fra"):
        run(service.beskeder(10, False))


def test_message_thread_reading_and_sensitive_refusal():
    service, _ = _service(beskeder=True)
    out = run(service.besked_traad("10", 5))
    assert out["emne"] == "Husk nissehuer"
    assert out["beskeder"][0]["sender_name"] == "Lone Lærer"
    assert "12345678" not in out["beskeder"][0]["content"]
    with pytest.raises(UserFacingError, match="følsom"):
        run(service.besked_traad("11", 5))


def test_thread_list_skips_sensitive():
    service, _ = _service(beskeder=True)
    out = run(service.beskeder(10, True))
    assert [t["subject"] for t in out["beskedtraade"]] == ["Husk nissehuer"]


def test_expired_login_gives_clear_message():
    service = AulaService(Settings(mitid_username="test"))
    service._get_client = AsyncMock(side_effect=AulaLoginRequiredError("udløbet", 401))
    with pytest.raises(UserFacingError, match="aula_log_ind"):
        run(service.boern())


@pytest.mark.parametrize(("beskeder", "expected"), [(False, False), (True, True)])
def test_message_tools_only_exist_when_switched_on(beskeder, expected):
    save_settings(Settings(mitid_username="x", beskeder=beskeder))

    async def tools():
        async with Client(build_server(AulaService())) as c:
            return {t.name for t in (await c.list_tools()).tools}

    names = run(tools())
    assert ("aula_beskeder" in names) is expected
    assert ("aula_besked_traad" in names) is expected
    assert "aula_ugeoverblik" in names


def test_tool_answer_through_mcp():
    service, _ = _service(beskeder=False)

    async def call():
        async with Client(build_server(service)) as c:
            result = await c.call_tool("aula_boern", {})
            return json.loads(result.content[0].text)

    out = run(call())
    assert out == {
        "boern": [
            {"name": "Emma Hansen", "institution_name": "Byskolen"},
            {"name": "Oliver Hansen", "institution_name": "Byskolen"},
        ]
    }
