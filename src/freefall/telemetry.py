"""Local-only JSONL log of timings and events. Nothing ever leaves the machine.

One file per session under `runs/`. Each line is a JSON object with `t`
(session seconds), `type` and fields. Frames are not stored, only their
sizes and timestamps. Full logs include text. Configured sessions default to timing metadata only.
"""

from __future__ import annotations

import json
import os
import re
import time
import uuid
from codecs import BOM_UTF8
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .clock import SessionClock


class Telemetry:
    @classmethod
    def configured(cls, cfg, clock: SessionClock, session_id: str | None = None):
        days = cfg.log_retention_days
        if days > 0:
            # Expire only logs explicitly created under a retention policy, never legacy files.
            cutoff = time.time() - days * 86400
            for path in Path(cfg.runs_dir).glob("freefall-*.jsonl"):
                if not re.fullmatch(r"freefall-[0-9a-f]{32}\.jsonl", path.name):
                    continue
                try:
                    if not path.is_symlink() and path.is_file() and path.stat().st_mtime < cutoff:
                        path.unlink()
                except FileNotFoundError:
                    pass  # another session expired it
        return cls(cfg.runs_dir, clock, session_id, enabled=days != 0, log_text=cfg.log_text, managed=days > 0)

    def __init__(
        self,
        runs_dir: str | Path,
        clock: SessionClock,
        session_id: str | None = None,
        enabled: bool = True,
        *,
        log_text: bool = True,
        managed: bool = False,
    ):
        self.log_text = log_text
        self.clock = clock
        self.session_id = session_id or time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        self.enabled = enabled
        self.path: Path | None = None
        self._fh = None
        if enabled:
            d = Path(runs_dir)
            # Typed text lands here: a new runs dir and every log are owner-only.
            # An existing dir keeps the mode its owner gave it.
            d.mkdir(mode=0o700, parents=True, exist_ok=True)
            self.path = d / (f"freefall-{uuid.uuid4().hex}.jsonl" if managed else f"{self.session_id}.jsonl")
            fd = os.open(self.path, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
            self._fh = os.fdopen(fd, "a", encoding="utf-8")

    def event(self, type_: str, **fields: Any) -> None:
        if not self._fh:
            return
        if not self.log_text:
            from .commands import VERBS

            # Allow known metadata only. Commands, replies, context and errors can all echo user input.
            safe: dict[str, Any] = {k: v for k, v in fields.items() if isinstance(v, (int, float)) or v is None}
            if type_ == "timing":
                verb = fields["command"].strip().partition(" ")[0]
                safe["command"] = verb if verb in VERBS else "[redacted]"
                safe["clocks"] = fields["clocks"]
            elif type_ == "run_done":
                safe["status"] = fields["status"]
                if fields.get("turns") == 0 and fields.get("summary") in VERBS:
                    safe["summary"] = fields["summary"]
            fields = safe
        rec = {"t": round(self.clock.now(), 4), "type": type_, **fields}
        self._fh.write(json.dumps(rec, default=str) + "\n")
        self._fh.flush()

    def close(self) -> None:
        if self._fh:
            self._fh.close()
            self._fh = None


class RunRecordError(ValueError):
    def __init__(self, line: int, message: str, *, unterminated: bool = False) -> None:
        super().__init__(f"line {line}: {message}")
        self.unterminated = unterminated


def iter_run(path: str | Path) -> Iterator[dict[str, Any]]:
    """Read events in order, identifying a possibly interrupted final write."""
    with Path(path).open("rb") as fh:
        for lineno, row in enumerate(fh, 1):
            # Windows PowerShell may prepend a BOM to the file, never to each record.
            if lineno == 1:
                row = row.removeprefix(BOM_UTF8)
            if not row.strip():
                continue
            unterminated = not row.endswith(b"\n")
            # Decode each record separately so a partial UTF-8 sequence at EOF
            # does not prevent earlier records from being read.
            try:
                line = row.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise RunRecordError(
                    lineno,
                    "invalid UTF-8",
                    unterminated=unterminated and exc.reason == "unexpected end of data",
                ) from None
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                raise RunRecordError(lineno, "invalid JSON record", unterminated=unterminated) from None
            if not isinstance(record, dict) or not isinstance(record.get("type"), str):
                raise RunRecordError(lineno, "expected an event object with a string type")
            yield record


def read_run(path: str | Path) -> list[dict[str, Any]]:
    return list(iter_run(path))
