"""Data loading helpers for files and Streamlit upload objects."""

from __future__ import annotations

import io
import json
import re
from pathlib import Path
from typing import Any

import pandas as pd

from core.utils import InputSource, safe_profile_name


def _file_to_bytes(file_obj_or_path: Any) -> bytes:
    if hasattr(file_obj_or_path, "getvalue"):
        return file_obj_or_path.getvalue()
    with open(file_obj_or_path, "rb") as handle:
        return handle.read()


def load_tariff_excel(file_obj_or_path: Any, sheet_name: str = "Validated Data") -> pd.DataFrame:
    data = _file_to_bytes(file_obj_or_path)
    workbook = pd.ExcelFile(io.BytesIO(data))
    if sheet_name not in workbook.sheet_names:
        available = ", ".join(workbook.sheet_names)
        raise ValueError(f"Tariff workbook must include sheet `{sheet_name}`. Found: {available}")
    return pd.read_excel(io.BytesIO(data), sheet_name=sheet_name)


def load_dam_csv(file_obj_or_path: Any) -> pd.DataFrame:
    data = _file_to_bytes(file_obj_or_path)
    return pd.read_csv(io.BytesIO(data))


def load_settlement_csv(file_obj_or_path: Any) -> pd.DataFrame:
    data = _file_to_bytes(file_obj_or_path)
    return pd.read_csv(io.BytesIO(data))


def load_single_profile_json(file_obj_or_path: Any) -> tuple[str, dict[str, Any]]:
    data = _file_to_bytes(file_obj_or_path)
    profile = json.loads(data.decode("utf-8"))
    name_hint = getattr(file_obj_or_path, "name", None)
    if not name_hint:
        name_hint = Path(file_obj_or_path).name
    metadata = profile.get("metadata", {})
    building = metadata.get("building_type")
    occupants = metadata.get("occupants")
    heating = metadata.get("heating_system")
    evs = metadata.get("how_many_evs", 0)

    def _clean_label(value: Any) -> str:
        text = str(value).replace("-", " ").replace("_", " ").strip()
        return text.title()

    if building is not None and occupants is not None and heating is not None:
        profile_name = f"{_clean_label(building)} | {occupants} Occupants | {_clean_label(heating)}"
        try:
            if float(evs) > 0:
                profile_name += f" | {int(float(evs))} EV"
        except (TypeError, ValueError):
            pass
    else:
        profile_name = safe_profile_name(name_hint)

    metadata["profile_name"] = profile_name
    metadata["source_file"] = Path(name_hint).name
    profile["metadata"] = metadata
    return profile_name, profile


def load_profiles(file_objects_or_paths: list[Any]) -> dict[str, dict[str, Any]]:
    profiles: dict[str, dict[str, Any]] = {}
    for obj in file_objects_or_paths:
        profile_name, payload = load_single_profile_json(obj)
        original_name = profile_name
        suffix = 2
        while profile_name in profiles:
            profile_name = f"{original_name} {suffix}"
            suffix += 1
        profiles[profile_name] = payload
    return profiles


def discover_default_profile_paths(base_dir: Path) -> list[Path]:
    patterns = [
        "energy-profile-*.json",
        "*profile.json",
        "*profile*.json",
    ]
    seen: set[Path] = set()
    results: list[Path] = []
    for pattern in patterns:
        for path in sorted(base_dir.glob(pattern)):
            if path.is_file() and path not in seen:
                seen.add(path)
                results.append(path)
    # Keep profile-like files only to avoid accidental unrelated JSON inputs.
    filtered = [p for p in results if re.search(r"profile", p.name, flags=re.IGNORECASE)]
    return filtered


def resolve_source(uploaded_obj: Any | None, default_path: Path | None, dataset_label: str) -> tuple[Any | None, InputSource]:
    if uploaded_obj is not None:
        filename = getattr(uploaded_obj, "name", dataset_label)
        return uploaded_obj, InputSource(label=f"Uploaded: {filename}", source_type="uploaded", exists=True)
    if default_path and default_path.exists():
        return default_path, InputSource(label=f"Default: {default_path.name}", source_type="default", exists=True)
    return None, InputSource(label="Missing input", source_type="missing", exists=False)
