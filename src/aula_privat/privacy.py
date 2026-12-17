"""Privatlivsfilteret.

Alt, hvad assistenten henter fra Aula, går gennem dette filter, før det
sendes videre til AI'en. Filteret

* udelader alt, som Aula har markeret som følsomt (følsomme beskedtråde og
  sikre filer),
* fjerner kontaktoplysninger (mailadresser, telefonnumre, adresser),
  profilbilleder, links og interne ID-numre,
* fjerner mailadresser, danske telefonnumre og CPR-numre fra al fritekst,
* forkorter meget lange tekster.

Filteret er ikke en anonymisering: navne og indhold i opslag og beskeder
bliver stadig sendt videre, fordi det er dem, du beder om at få overblik over.
"""

import datetime
import enum
import re
from dataclasses import dataclass, field
from typing import Any

from aula.models.base import AulaDataClass
from aula.utils.html import html_to_plain

MAX_TEXT = 3000

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
CPR_RE = re.compile(r"(?<![\d-])\d{6}-?\d{4}(?![\d-])")
PHONE_RE = re.compile(
    r"(?<![\d-])(?:(?:\+|00)45[ ]?)?(?:\d{8}|\d{2} \d{2} \d{2} \d{2}|\d{4} \d{4})(?![\d-])"
)

#: Felter, der aldrig sendes videre.
DROP_KEYS = frozenset(
    {
        "_raw",
        "address",
        "city",
        "postal_code",
        "municipality",
        "email",
        "email_enabled",
        "mobile_phone",
        "phone_number",
        "profile_picture",
        "image",
        "media",
        "unilogin",
        "user_name",
        "permissions",
        "module_permissions",
        "recipients",
        "content_html",
        "link",
        "deep_link",
        "url",
        "institution_code",
        "selector",
        "sort_order",
        "color",
        "icon",
        "pill",
        "symbol",
        "metadata",
        "widget_id",
        "widget_supplier",
        "widget_type",
        "dashboard",
        "uni_group_type",
        "scanning_status",
        "push_enabled",
    }
)

#: ID-felter, som assistenten har brug for (for at kunne åbne en beskedtråd).
KEEP_IDS = frozenset({"thread_id"})

#: Felter, der markerer noget som følsomt i Aula.
SENSITIVE_FLAGS = ("is_sensitive", "is_secure")


@dataclass
class FilterReport:
    """Hvad filteret har udeladt, så AI'en kan fortælle det til dig."""

    folsomme_udeladt: int = 0
    kontaktoplysninger_fjernet: int = 0
    _seen: set = field(default_factory=set, repr=False)

    def as_note(self) -> dict[str, Any] | None:
        note: dict[str, Any] = {}
        if self.folsomme_udeladt:
            note["folsomme_elementer_udeladt"] = self.folsomme_udeladt
        if self.kontaktoplysninger_fjernet:
            note["kontaktoplysninger_fjernet_fra_tekst"] = self.kontaktoplysninger_fjernet
        return note or None


def _drop_key(key: str) -> bool:
    if key in KEEP_IDS:
        return False
    if key in DROP_KEYS:
        return True
    if key == "id" or key.endswith("_id") or key.endswith("_ids"):
        return True
    if key.endswith("_url") or key.endswith("_urls"):
        return True
    if key.startswith("can_"):
        return True
    return False


def scrub_text(text: str, report: FilterReport | None = None) -> str:
    """Fjern mailadresser, CPR-numre og telefonnumre fra en tekst."""
    count = 0

    def _sub(pattern: re.Pattern, label: str, value: str) -> str:
        nonlocal count
        new, n = pattern.subn(label, value)
        count += n
        return new

    text = _sub(EMAIL_RE, "[mail fjernet]", text)
    text = _sub(CPR_RE, "[CPR fjernet]", text)
    text = _sub(PHONE_RE, "[telefon fjernet]", text)
    if report is not None:
        report.kontaktoplysninger_fjernet += count
    if len(text) > MAX_TEXT:
        text = text[:MAX_TEXT].rstrip() + " … [forkortet]"
    return text


def _is_sensitive(value: dict[str, Any]) -> bool:
    return any(value.get(flag) is True for flag in SENSITIVE_FLAGS)


def _attachment_names(items: list[Any]) -> list[str]:
    names = []
    for item in items:
        if isinstance(item, AulaDataClass):
            item = dict(item)
        if isinstance(item, dict):
            name = item.get("name") or item.get("file_name") or item.get("title")
            if isinstance(name, str) and name.strip():
                names.append(name.strip())
    return names


_DROP = object()


#: Felter med ID'er på dine børn, som oversættes til navne.
CHILD_REF_KEYS = {"belongs_to": "barn", "belongs_to_profiles": "boern"}


def clean(
    value: Any,
    report: FilterReport | None = None,
    *,
    child_names: dict[int, str] | None = None,
) -> Any:
    """Kør en Aula-værdi (model, dict, liste ...) gennem filteret.

    ``child_names`` oversætter dine børns ID-numre til navne, så AI'en kan se,
    hvilket barn en begivenhed hører til, uden at få ID-numrene.
    """
    report = report if report is not None else FilterReport()
    result = _clean(value, report, child_names or {})
    return None if result is _DROP else result


def _child_ref(item: Any, names: dict[int, str]) -> Any:
    if isinstance(item, list):
        found = [names[i] for i in item if i in names]
        return sorted(set(found), key=found.index) or None
    return names.get(item)


def _clean(value: Any, report: FilterReport, names: dict[int, str]) -> Any:
    if isinstance(value, AulaDataClass):
        value = dict(value)

    if isinstance(value, dict):
        if _is_sensitive(value):
            report.folsomme_udeladt += 1
            return _DROP
        out: dict[str, Any] = {}
        for key, item in value.items():
            key = str(key)
            if key == "attachments" and isinstance(item, list):
                names = _attachment_names(item)
                if names:
                    out["vedhaeftede_filer"] = names
                elif item:
                    out["antal_vedhaeftede_filer"] = len(item)
                continue
            if key.endswith("_html"):
                plain_key = key[: -len("_html")] or "tekst"
                if isinstance(item, str) and item.strip() and plain_key not in value:
                    plain = scrub_text(html_to_plain(item).strip(), report)
                    if plain:
                        out[plain_key] = plain
                continue
            if key in CHILD_REF_KEYS:
                ref = _child_ref(item, names)
                if ref and CHILD_REF_KEYS[key] not in out:
                    out[CHILD_REF_KEYS[key]] = ref
                continue
            if _drop_key(key) or key in SENSITIVE_FLAGS:
                continue
            cleaned = _clean(item, report, names)
            if cleaned is _DROP or cleaned is None or cleaned == "" or cleaned == [] or cleaned == {}:
                continue
            out[key] = cleaned
        return out

    if isinstance(value, list | tuple | set):
        items = [_clean(v, report, names) for v in value]
        return [i for i in items if i is not _DROP and i is not None]

    if isinstance(value, str):
        return scrub_text(value, report)

    if isinstance(value, datetime.datetime | datetime.date | datetime.time):
        return value.isoformat()

    if isinstance(value, enum.Enum):
        return value.value

    if isinstance(value, bool | int | float) or value is None:
        return value

    return scrub_text(str(value), report)
