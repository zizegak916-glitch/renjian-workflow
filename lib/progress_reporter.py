"""
进度报告器 — 生成可发给 Telegram 的短报告
"""


class ProgressReporter:
    def __init__(self, total: int = 180, done_chapters: list = None,
                 fanqie_published: list = None, github_pushed: list = None,
                 blocked: dict = None):
        self.total = total
        self.done_chapters = done_chapters or []
        self.fanqie_published = fanqie_published or []
        self.github_pushed = github_pushed or []
        self.blocked = blocked or {}

    def render_telegram(self) -> str:
        done = len(self.done_chapters)
        pct = done / self.total * 100 if self.total else 0

        lines = []
        lines.append(f"📊 《人间仍存》进度")
        lines.append(f"")
        lines.append(f"✅ 完成：{done}/{self.total} 章 ({pct:.1f}%)")
        lines.append(f"📕 番茄已发：{len(self.fanqie_published)}")
        lines.append(f"📦 GitHub 已推：{len(self.github_pushed)}")
        lines.append(f"")

        if self.blocked:
            lines.append(f"⚠️ 阻塞：")
            for ch, reason in sorted(self.blocked.items()):
                lines.append(f"  • 第{ch}章：{reason}")
            lines.append(f"")

        # 最近完成
        if self.done_chapters:
            recent = self.done_chapters[-3:]
            lines.append(f"📝 最近完成：{', '.join(f'第{c}章' for c in recent)}")

        msg = "\n".join(lines)
        # TG 单条限 4096，但 800 以内更稳
        return msg[:800]
