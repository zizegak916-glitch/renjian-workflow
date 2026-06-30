"""
内容过滤器 — 本地章节 → 番茄可发布章节
"""
import re
from dataclasses import dataclass


@dataclass
class FilterResult:
    ok: bool
    error: str = ""
    length: int = 0


class ContentFilter:
    """处理本地章节内容，使其适合番茄发布"""

    def __init__(self, min_length: int = 1000, strip_divider: bool = True,
                 smart_quotes_to_ascii: bool = True):
        self.min_length = min_length
        self.strip_divider = strip_divider
        self.smart_quotes_to_ascii = smart_quotes_to_ascii

    def filter(self, text: str) -> str:
        if self.strip_divider:
            text = self._strip_md_divider(text)
        if self.smart_quotes_to_ascii:
            text = self._convert_smart_quotes(text)
        # 段落规范化：多个连续空行 → 单个空行
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def validate(self, text: str) -> FilterResult:
        """检查过滤后长度"""
        filtered = self.filter(text)
        length = self._count_chinese_chars(filtered)
        ok = length >= self.min_length
        err = "" if ok else f"正文不足 {self.min_length} 字（实际 {length}）"
        return FilterResult(ok=ok, error=err, length=length)

    def _strip_md_divider(self, text: str) -> str:
        # 剥离 `## 人间仍存` 标题 + `---` 分隔线
        text = re.sub(r"^#+\s*人间仍存.*$", "", text, flags=re.MULTILINE)
        text = re.sub(r"^---+\s*$", "", text, flags=re.MULTILINE)
        return text

    def _convert_smart_quotes(self, text: str) -> str:
        # 中文引号 → 直引号
        return text.replace("\u201c", '"').replace("\u201d", '"').replace(
            "\u2018", "'").replace("\u2019", "'")

    def _count_chinese_chars(self, text: str) -> int:
        count = 0
        for c in text:
            if "\u4e00" <= c <= "\u9fff":
                count += 1
            elif "\u3000" <= c <= "\u303f":
                count += 1
            elif c.isalnum():
                count += 1
        return count
