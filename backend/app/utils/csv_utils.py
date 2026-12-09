from __future__ import annotations

from typing import Any


def sanitize_csv_cell(value: Any) -> Any:
    """
    Neutralize spreadsheet formula injection (CSV/Excel cells starting with =, +, -, @, tab, or CR).
    Numeric values are returned untouched.
    """
    if isinstance(value, (int, float)) or value is None:
        return value
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text

