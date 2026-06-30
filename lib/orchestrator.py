"""
工作流编排器 — 端到端：写作 → 校验 → 同步 → 状态报告
"""
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional

from chapter_validator import ChapterValidator, ValidationResult
from sync_manager import SyncManager
from workflow_state import WorkflowState


@dataclass
class OrchestratorReport:
    validation: ValidationResult = None
    sync: dict = field(default_factory=dict)
    state: str = "pending"


class WorkflowOrchestrator:
    def __init__(self, source: Path, destinations: dict, state_file: Optional[Path] = None):
        self.source = Path(source)
        self.destinations = {k: Path(v) for k, v in destinations.items()}
        self.validator = ChapterValidator()
        self.sync_mgr = SyncManager(
            source=self.source,
            destinations=list(self.destinations.items()),
        )
        self.state = WorkflowState(persist_to=state_file) if state_file else None

    def process_chapter(self, chapter: int, validate: bool = True, sync: bool = True,
                        dry_run: bool = False) -> dict:
        report = OrchestratorReport()

        if self.state:
            self.state.mark_status(chapter, "validating")

        # 1. 校验
        if validate:
            chapter_file = self._find_chapter_file(chapter)
            if chapter_file:
                report.validation = self.validator.validate(chapter_file)
                if not report.validation.passed:
                    report.state = "validation_failed"
                    if self.state:
                        self.state.mark_status(chapter, "failed",
                                               error=report.validation.error)
                    return {
                        "validation": report.validation,
                        "sync": {},
                        "state": report.state,
                    }

        if self.state:
            self.state.mark_status(chapter, "syncing")

        # 2. 同步到所有目的地
        if sync:
            report.sync = self.sync_mgr.sync(
                chapter_range=(chapter, chapter),
                dry_run=dry_run,
            )

        # 3. 标记完成
        if self.state:
            self.state.mark_status(chapter, "done")

        report.state = "synced" if sync else "validated"
        return {
            "validation": report.validation,
            "sync": report.sync,
            "state": report.state,
        }

    def _find_chapter_file(self, chapter: int):
        for pattern in [f"第{chapter:02d}章_*.txt", f"第{chapter}章_*.txt"]:
            matches = list(self.source.glob(pattern))
            if matches:
                return matches[0]
        return None
