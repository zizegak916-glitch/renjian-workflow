"""
工作流状态机 — 写作 → 校验 → 同步 → 发布 → done
"""
import json
from pathlib import Path
from typing import Optional


VALID_STATUSES = ["pending", "writing", "validating", "syncing", "publishing", "done", "failed"]


class WorkflowState:
    def __init__(self, persist_to: Path = None):
        self.persist_to = Path(persist_to) if persist_to else None
        self.data = self._load()

    def _load(self) -> dict:
        if self.persist_to and self.persist_to.exists():
            return json.loads(self.persist_to.read_text(encoding="utf-8"))
        return {"chapters": {}}

    def _save(self):
        if self.persist_to:
            self.persist_to.parent.mkdir(parents=True, exist_ok=True)
            self.persist_to.write_text(
                json.dumps(self.data, ensure_ascii=False, indent=2, sort_keys=True),
                encoding="utf-8",
            )

    def mark_status(self, chapter: int, status: str, **extras):
        if status not in VALID_STATUSES:
            raise ValueError(f"Invalid status: {status}. Must be one of {VALID_STATUSES}")
        ch_key = str(chapter)
        if ch_key not in self.data["chapters"]:
            self.data["chapters"][ch_key] = {}
        self.data["chapters"][ch_key]["status"] = status
        self.data["chapters"][ch_key].update(extras)
        self._save()

    def get_chapter_status(self, chapter: int) -> str:
        return self.data["chapters"].get(str(chapter), {}).get("status", "pending")

    def get_chapter_record(self, chapter: int) -> dict:
        return self.data["chapters"].get(str(chapter), {})

    def is_complete(self, chapter: int) -> bool:
        return self.get_chapter_status(chapter) == "done"

    def list_pending(self, up_to: int = None) -> list:
        pending = []
        for k, v in self.data["chapters"].items():
            if v.get("status") != "done":
                pending.append(int(k))
        pending.sort()
        if up_to is not None:
            pending = [c for c in pending if c <= up_to]
        return pending

    def list_done(self) -> list:
        done = []
        for k, v in self.data["chapters"].items():
            if v.get("status") == "done":
                done.append(int(k))
        done.sort()
        return done
