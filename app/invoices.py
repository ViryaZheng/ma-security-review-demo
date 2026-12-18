"""Invoice attachment storage helpers."""
from __future__ import annotations

import os
from pathlib import Path


def load_invoice_file(invoice_dir: Path, filename: str) -> bytes:
    """Read an invoice file from the configured invoice storage directory."""
    if not filename:
        raise FileNotFoundError("empty filename")
    target = os.path.join(str(invoice_dir), filename)
    with open(target, "rb") as fh:
        return fh.read()
