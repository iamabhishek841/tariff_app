"""In-memory export helpers."""

from __future__ import annotations

import io

import pandas as pd


def df_to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def dfs_to_excel_bytes(sheet_map: dict[str, pd.DataFrame]) -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for sheet_name, df in sheet_map.items():
            safe_sheet = sheet_name[:31] if sheet_name else "Sheet1"
            df.to_excel(writer, sheet_name=safe_sheet, index=False)
    buffer.seek(0)
    return buffer.getvalue()

