"""
同步管理器 — 把写作输出分发到多个目的地
"""
from dataclasses import dataclass, field
from pathlib import Path
import re
from datetime import datetime
import shutil


@dataclass
class SyncReport:
    success_count: int = 0
    skipped_count: int = 0
    failed_count: int = 0
    failed_chapters: list = field(default_factory=list)
    skipped_chapters: list = field(default_factory=list)
    mode: str = "real"  # or "dry_run"


class SyncManager:
    """把章节正文分发到 github / fanqie / obsidian 三个目的地"""

    def __init__(self, source: Path, destinations: list):
        """
        source: 写作输出根目录
        destinations: [(name, path), ...]  例如 [("github", github_dir), ("fanqie", fanqie_dir)]
        """
        self.source = Path(source)
        self.destinations = destinations
        self._dest_map = dict(destinations)

    def sync(self, chapter_range: tuple, dry_run: bool = False) -> dict:
        """
        sync((start, end))
        return: {"github": SyncReport, "fanqie": SyncReport, ...}
        """
        results = {}
        for name, path in self.destinations:
            results[name] = self._sync_to_one(name, path, chapter_range, dry_run)
        return results

    def _sync_to_one(self, name: str, dst: Path, chapter_range: tuple, dry_run: bool) -> SyncReport:
        report = SyncReport(mode="dry_run" if dry_run else "real")
        start, end = chapter_range

        for ch in range(start, end + 1):
            src_file = self._find_chapter_file(ch)
            if src_file is None:
                report.skipped_count += 1
                report.skipped_chapters.append(ch)
                continue

            if name == "obsidian":
                dst_file = self._obsidian_filename(dst, ch, src_file.name)
            else:
                dst_file = dst / src_file.name

            if dry_run:
                report.success_count += 1
                continue

            try:
                dst_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_file, dst_file)
                report.success_count += 1
            except Exception as e:
                report.failed_count += 1
                report.failed_chapters.append((ch, str(e)))
        return report

    def _find_chapter_file(self, chapter: int):
        """找匹配的章节文件：第01章_xxx.txt / 第1章_xxx.txt"""
        for pattern in [f"第{chapter:02d}章_*.txt", f"第{chapter}章_*.txt"]:
            matches = list(self.source.glob(pattern))
            if matches:
                return matches[0]
        return None

    def _obsidian_filename(self, dst: Path, chapter: int, original_name: str) -> Path:
        """Obsidian 用日期前缀 + 原文件名"""
        today = datetime.now().strftime("%Y-%m-%d")
        # 取标题部分
        title_match = re.match(r"第\d+章_(.+)\.txt", original_name)
        title = title_match.group(1) if title_match else "无题"
        new_name = f"{today} 第{chapter:02d}章_{title}.md"
        return dst / new_name
