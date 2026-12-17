"""Dine indstillinger: MitID-brugernavn og om beskeder må læses."""

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from .paths import settings_file


@dataclass
class Settings:
    mitid_username: str = ""
    #: Om assistenten må læse Aula-beskeder. Slået fra som udgangspunkt,
    #: fordi beskeder ofte handler om andre børn end dine egne.
    beskeder: bool = False
    #: Til MitID, der er knyttet til en privat organisation.
    privat_organisation: bool = False
    #: "app" (MitID-appen) eller "kodeviser".
    mitid_metode: str = "app"


def load_settings(path: Path | None = None) -> Settings:
    path = path or settings_file()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return Settings()
    if not isinstance(raw, dict):
        return Settings()
    known = Settings.__dataclass_fields__
    return Settings(**{k: v for k, v in raw.items() if k in known})


def save_settings(settings: Settings, path: Path | None = None) -> None:
    path = path or settings_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(settings), indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)
