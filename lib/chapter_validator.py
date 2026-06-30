"""
章节验证器 — 实施排雷手册 v2.3 §字数/破折号/禁词
"""
from dataclasses import dataclass
from pathlib import Path
import re


@dataclass
class ValidationResult:
    passed: bool
    word_count: int = 0
    em_dash_count: int = 0
    forbidden_found: list = None
    error: str = ""

    def __post_init__(self):
        if self.forbidden_found is None:
            self.forbidden_found = []


class ChapterValidator:
    """对单个章节正文做规则检查（排雷手册硬约束）"""

    # 排雷手册 v2.3 §禁词
    FORBIDDEN_WORDS = [
        "冷损", "胸冷", "体弱", "写没", "候源",
        "活人锚点", "本章代价", "候而未决",
    ]

    MIN_WORDS = 2000
    MAX_WORDS = 3300
    MAX_EM_DASH = 5

    def __init__(self, min_words=None, max_words=None, max_em_dash=None):
        if min_words is not None:
            self.MIN_WORDS = min_words
        if max_words is not None:
            self.MAX_WORDS = max_words
        if max_em_dash is not None:
            self.MAX_EM_DASH = max_em_dash

    def validate(self, path: Path) -> ValidationResult:
        text = path.read_text(encoding="utf-8")

        word_count = self._count_chinese_chars(text)
        em_dash_count = self._count_em_dashes(text)
        forbidden_found = self._find_forbidden(text)

        errors = []

        if word_count < self.MIN_WORDS:
            errors.append(f"字数不足：{word_count} < {self.MIN_WORDS}")
        elif word_count > self.MAX_WORDS:
            errors.append(f"字数超出：{word_count} > {self.MAX_WORDS}")

        if em_dash_count > self.MAX_EM_DASH:
            errors.append(f"破折号过多：{em_dash_count} > {self.MAX_EM_DASH}")

        if forbidden_found:
            errors.append(f"禁词出现：{', '.join(forbidden_found)}")

        return ValidationResult(
            passed=(len(errors) == 0),
            word_count=word_count,
            em_dash_count=em_dash_count,
            forbidden_found=forbidden_found,
            error="；".join(errors) if errors else "",
        )

    def _count_chinese_chars(self, text: str) -> int:
        """只数中文字符（CJK + 中文标点 + 数字 + ASCII）"""
        count = 0
        for c in text:
            # 中文字符
            if "\u4e00" <= c <= "\u9fff":
                count += 1
            # 中文标点
            elif "\u3000" <= c <= "\u303f":
                count += 1
            # 半角全角数字字母
            elif c.isalnum():
                count += 1
            # 半角空格不算
        return count

    def _count_em_dashes(self, text: str) -> int:
        """数中文破折号 —— 出现次数（按字符，不是字符对）"""
        # —— 是 1 个字符（U+2014 × 2）
        return text.count("——")

    def _find_forbidden(self, text: str) -> list:
        found = []
        for word in self.FORBIDDEN_WORDS:
            if word in text:
                found.append(word)
        return found
