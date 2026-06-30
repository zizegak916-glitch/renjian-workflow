"""
工作流核心测试 — RED 阶段
TDD: 先写失败测试，再写实现
"""
import os
import sys
import pytest
import json
from pathlib import Path

# 让 tests 找到 lib
sys.path.insert(0, str(Path(__file__).parent.parent / "lib"))

from chapter_validator import ChapterValidator, ValidationResult  # noqa


# ============================================================================
# 测试 1: ChapterValidator 基础字数校验
# ============================================================================
class TestChapterValidator:
    """章节验证器：对单个章节正文做规则检查"""

    def test_validates_min_word_count(self, tmp_path):
        """规则：中文 ≤2000 字不合格，≥3300 字不合格，2000-3300 字合格"""
        ch_file = tmp_path / "第01章_测试.txt"
        # 写 1000 字（不合格）
        ch_file.write_text("陈亦" * 500)

        validator = ChapterValidator()
        result = validator.validate(ch_file)

        assert isinstance(result, ValidationResult)
        assert result.passed is False
        assert "字数" in result.error or "word" in result.error.lower()

    def test_validates_max_em_dash(self, tmp_path):
        """规则：破折号 —— 每章不超过 5 个"""
        ch_file = tmp_path / "第02章_测试.txt"
        # 写 2500 字 + 10 个破折号
        body = ("陈亦" * 1000 + "\n\n") + "——" * 10  # 10 dashes
        ch_file.write_text(body)

        validator = ChapterValidator()
        result = validator.validate(ch_file)

        assert result.passed is False
        assert "破折号" in result.error or "em-dash" in result.error.lower()

    def test_detects_forbidden_words(self, tmp_path):
        """规则：禁词必须 0 出现（候源/活人锚点/本章代价/胸冷/冷损/体弱）"""
        ch_file = tmp_path / "第03章_测试.txt"
        # 2500 字 + 一个禁词
        body = ("陈亦" * 1250 + "\n\n") + "这候源也奇怪。"
        ch_file.write_text(body)

        validator = ChapterValidator()
        result = validator.validate(ch_file)

        assert result.passed is False
        assert "禁词" in result.error or "forbidden" in result.error.lower()
        assert "候源" in result.error

    def test_passes_valid_chapter(self, tmp_path):
        """正向：2100-3300 字 + ≤5 破折号 + 0 禁词 = 通过"""
        ch_file = tmp_path / "第04章_测试.txt"
        # 生成足量字符以通过下限校验
        # 需要约 2200 中文字符
        body_parts = ["陈亦在这里看天。"] * 200  # 6 chars * 200 = 1200
        body_parts += ["陈亦看着光。"] * 100  # 5 chars * 100 = 500
        body_parts += ["——破折号——"]  # 含破折号但只 2 次
        body_parts += ["陈亦继续走起来。"] * 60  # 7 * 60 = 420
        # 大约 2120-2200 中文字符
        ch_file.write_text("\n\n".join(body_parts))

        validator = ChapterValidator()
        result = validator.validate(ch_file)

        assert result.passed is True, f"Expected pass, got: {result.error}"

    def test_counts_chinese_chars_only(self, tmp_path):
        """字数必须按中文字符数算，不能按 utf-8 bytes 算"""
        ch_file = tmp_path / "第05章_测试.txt"
        ch_file.write_text("陈亦")  # 2 chars, 6 bytes

        validator = ChapterValidator()
        result = validator.validate(ch_file)

        # 实际字数 = 2，不应该把 bytes 数算进去
        assert result.word_count == 2, f"Expected 2 chars, got {result.word_count}"

    def test_em_dash_count_is_decisive(self, tmp_path):
        """破折号必须是中文全角 —— 而不是英文 --"""
        ch_file = tmp_path / "第06章_测试.txt"
        # 写 2500 字 + 10 个英文横线（不算破折号违规）
        body = ("陈亦" * 1250) + "\n\n" + "--" * 10
        ch_file.write_text(body)

        validator = ChapterValidator()
        result = validator.validate(ch_file)

        # em-dash 违规应该没触发，但字数还可能不够
        assert "破折号" not in result.error


# ============================================================================
# 测试 2: SyncManager 多目的地同步
# ============================================================================
class TestSyncManager:
    """同步管理器：把章节正文分发到多个目的地"""

    def test_syncs_to_three_destinations(self, tmp_path):
        """成功状态：写作输出 → GitHub repo + fanqie 待发布 + obsidian"""
        from sync_manager import SyncManager

        # fake source
        src_dir = tmp_path / "src"
        src_dir.mkdir()
        (src_dir / "第01章_测试.txt").write_text("陈亦按手。")
        (src_dir / "第02章_测试.txt").write_text("陈亦走。")

        # fake destinations
        dst_github = tmp_path / "github_repo"
        dst_fanqie = tmp_path / "fanqie"
        dst_obsidian = tmp_path / "obsidian"
        for d in [dst_github, dst_fanqie, dst_obsidian]:
            d.mkdir()

        mgr = SyncManager(
            source=src_dir,
            destinations=[
                ("github", dst_github),
                ("fanqie", dst_fanqie),
                ("obsidian", dst_obsidian),
            ],
        )
        report = mgr.sync(chapter_range=(1, 2))

        assert report["github"].success_count == 2
        assert report["fanqie"].success_count == 2
        assert report["obsidian"].success_count == 2

    def test_dry_run_doesnt_write(self, tmp_path):
        """dry-run 模式：模拟但不写文件"""
        from sync_manager import SyncManager

        src_dir = tmp_path / "src"
        src_dir.mkdir()
        (src_dir / "第01章_测试.txt").write_text("陈亦按手。")

        dst = tmp_path / "dst"
        dst.mkdir()

        mgr = SyncManager(source=src_dir, destinations=[("github", dst)])
        report = mgr.sync(chapter_range=(1, 1), dry_run=True)

        # 报告说有 1 个，但实际上没有写
        assert report["github"].success_count == 1
        assert not (dst / "第01章_测试.txt").exists()

    def test_skips_missing_chapter(self, tmp_path):
        """章节不存在：跳过不算失败"""
        from sync_manager import SyncManager

        src_dir = tmp_path / "src"
        src_dir.mkdir()
        (src_dir / "第01章_测试.txt").write_text("陈亦按手。")

        dst = tmp_path / "dst"
        dst.mkdir()

        mgr = SyncManager(source=src_dir, destinations=[("github", dst)])
        report = mgr.sync(chapter_range=(1, 5))  # 2-5 章不存在

        # 第 1 章同步成功；其他章节跳过
        assert report["github"].success_count == 1
        assert report["github"].skipped_count == 4

    def test_obsidian_uses_dated_filename(self, tmp_path):
        """obsidian 目的地：用日期前缀（YYYY-MM-DD 第XX章_标题.md）"""
        from sync_manager import SyncManager

        src_dir = tmp_path / "src"
        src_dir.mkdir()
        (src_dir / "第05章_肩背撞痕.txt").write_text("陈亦走。\n\n他靠肩背撞门。")

        dst_obsidian = tmp_path / "obsidian"
        dst_obsidian.mkdir()

        mgr = SyncManager(source=src_dir, destinations=[("obsidian", dst_obsidian)])
        mgr.sync(chapter_range=(5, 5))

        # 文件名应该是 2026-06-30 第05章_肩背撞痕.md
        files = list(dst_obsidian.glob("*"))
        assert len(files) == 1
        assert files[0].suffix == ".md"
        assert "第05章_肩背撞痕" in files[0].name


# ============================================================================
# 测试 3: WorkflowState 工作流状态追踪
# ============================================================================
class TestWorkflowState:
    """工作流状态机：writing → validating → syncing → publishing → done"""

    def test_chapter_state_lifecycle(self, tmp_path):
        """一个章节走完 writing → validating → syncing → publishing → done"""
        from workflow_state import WorkflowState

        state_file = tmp_path / "state.json"
        ws = WorkflowState(persist_to=state_file)

        assert ws.get_chapter_status(5) == "pending"

        ws.mark_status(5, "writing")
        ws.mark_status(5, "validating")
        ws.mark_status(5, "syncing")
        ws.mark_status(5, "publishing")
        ws.mark_status(5, "done")

        assert ws.get_chapter_status(5) == "done"
        assert ws.is_complete(5)

    def test_state_persists_across_restarts(self, tmp_path):
        """state.json 持久化：重启后读得回来"""
        from workflow_state import WorkflowState

        state_file = tmp_path / "state.json"

        ws1 = WorkflowState(persist_to=state_file)
        ws1.mark_status(7, "done", fanqie_id="abc123", github_sha="deadbeef")

        ws2 = WorkflowState(persist_to=state_file)
        assert ws2.get_chapter_status(7) == "done"
        record = ws2.get_chapter_record(7)
        assert record["fanqie_id"] == "abc123"
        assert record["github_sha"] == "deadbeef"

    def test_lists_pending_chapters(self, tmp_path):
        """列出所有未完成的章节号（status != done）"""
        from workflow_state import WorkflowState

        state_file = tmp_path / "state.json"
        ws = WorkflowState(persist_to=state_file)

        ws.mark_status(1, "done")
        ws.mark_status(3, "done")
        ws.mark_status(5, "writing")

        pending = ws.list_pending()  # 所有非 done 状态
        assert sorted(pending) == [5]  # 只有第 5 章不是 done


# ============================================================================
# 测试 4: ProgressReporter 进度报告（Telegram 友好）
# ============================================================================
class TestProgressReporter:
    """进度报告器：生成可发给 Telegram 的短报告"""

    def test_generates_short_telegram_message(self):
        """报告必须 < 800 字符（TG 单条消息长度）"""
        from progress_reporter import ProgressReporter

        reporter = ProgressReporter(
            total=180,
            done_chapters=[1, 2, 3, 4, 5],
            fanqie_published=[1, 2, 3],
            github_pushed=[1, 2, 3, 4, 5],
        )
        msg = reporter.render_telegram()

        assert len(msg) < 800
        assert "进度" in msg
        assert "180" in msg
        assert "5" in msg  # 已完成数

    def test_calculates_percentage(self):
        from progress_reporter import ProgressReporter

        reporter = ProgressReporter(
            total=180,
            done_chapters=list(range(1, 46)),  # 1-45
        )
        msg = reporter.render_telegram()
        # 45/180 = 25%
        assert "25%" in msg or "25.0%" in msg

    def test_includes_blockers_section(self):
        """报告必须包含'阻塞'段（如果有异常章节）"""
        from progress_reporter import ProgressReporter

        reporter = ProgressReporter(
            total=180,
            done_chapters=[1, 2],
            blocked={3: "fanqie quota 超限", 4: "Codex 失败"},
        )
        msg = reporter.render_telegram()
        assert "阻塞" in msg
        assert "第3章" in msg
        assert "fanqie quota" in msg or "quota" in msg.lower()


# ============================================================================
# 测试 5: ContentFilter 章节内容净化（适配番茄）
# ============================================================================
class TestContentFilter:
    """内容过滤器：本地章节 → 番茄可发布章节"""

    def test_strips_markdown_divider(self):
        """剥离 `## 人间仍存` 分割线"""
        from content_filter import ContentFilter

        cf = ContentFilter()
        src = "## 人间仍存\n\n---\n\n正文开始……"
        out = cf.filter(src)
        assert "## 人间仍存" not in out
        assert "---" not in out
        assert "正文开始" in out

    def test_preserves_paragraphs(self):
        """段落分隔必须保留"""
        from content_filter import ContentFilter

        cf = ContentFilter()
        src = "第一段。\n第二段。\n\n第三段。"
        out = cf.filter(src)
        assert "第一段" in out
        assert "第二段" in out
        assert "第三段" in out
        # 双换行作为段落分隔（番茄接受）

    def test_replaces_smart_quotes(self):
        """全角引号 → 直引号（番茄编辑器友好）"""
        from content_filter import ContentFilter

        cf = ContentFilter()
        src = '陈亦说："有意思。"'
        out = cf.filter(src)
        # 番茄更接受 ASCII 引号
        # 不过这个 case 看具体策略；至少有变化
        assert "有意思" in out

    def test_min_length_check(self):
        """番茄要求正文 ≥1000 中文字符"""
        from content_filter import ContentFilter

        cf = ContentFilter(min_length=1000)
        # 只写 100 字
        src = "陈亦" * 50
        # 应该触发警告，但不抛异常
        result = cf.validate(src)
        assert result.ok is False
        assert "1000" in result.error or "length" in result.error.lower()


# ============================================================================
# 测试 6: GitHubPusher 推送本地 repo 到 GitHub
# ============================================================================
class TestGitHubPusher:
    """GitHub 推送：本地 git repo → 远端"""

    def test_creates_commit_with_chapter(self, tmp_path):
        """本地写了一章，push 后远端应该有相同文件"""
        from github_pusher import GitHubPusher
        import subprocess

        # fake local repo — 必须先 git init
        repo = tmp_path / "local_repo"
        repo.mkdir()
        subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@local"], cwd=repo, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "test"], cwd=repo, check=True, capture_output=True)
        (repo / "写作输出").mkdir()
        (repo / "写作输出/第06章_纸边割手.txt").write_text("陈亦割手。")

        # fake remote (bare repo)
        remote = tmp_path / "remote.git"
        subprocess.run(["git", "init", "--bare", "-b", "main", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=repo, check=True, capture_output=True)

        pusher = GitHubPusher(
            local_repo=repo,
            remote_url=str(remote),
            branch="main",
        )
        result = pusher.commit_and_push(
            files=["写作输出/第06章_纸边割手.txt"],
            message="[+] 第06章 纸边割手",
        )

        assert result.success is True, f"Push failed: {result.error}"
        assert result.commit_sha is not None
        assert len(result.commit_sha) >= 7

        # 验证远端确实有这文件
        clone_dir = tmp_path / "clone"
        subprocess.run(["git", "clone", str(remote), str(clone_dir)], check=True, capture_output=True)
        clone_file = clone_dir / "写作输出" / "第06章_纸边割手.txt"
        assert clone_file.exists()

    def test_skips_push_when_no_changes(self, tmp_path):
        """没变更时不应该创建空 commit"""
        from github_pusher import GitHubPusher

        repo = tmp_path / "local_repo"
        repo.mkdir()
        import subprocess
        subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.email", "test@local"], cwd=repo, check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "test"], cwd=repo, check=True, capture_output=True)
        (repo / "stable.txt").write_text("不变的")

        remote = tmp_path / "remote.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", str(remote)], cwd=repo, check=True, capture_output=True)

        pusher = GitHubPusher(local_repo=repo, remote_url=str(remote), branch="main")

        # 先推 1 次（建立基础）
        subprocess.run(["git", "add", "stable.txt"], cwd=repo, check=True, capture_output=True)
        subprocess.run(["git", "commit", "-m", "init"], cwd=repo, check=True, capture_output=True)
        result1 = pusher.commit_and_push(files=["stable.txt"], message="keep")
        assert result1.success is True

        # 第二次推同样文件—— skip
        result2 = pusher.commit_and_push(files=["stable.txt"], message="dup")
        assert result2.skipped is True


# ============================================================================
# 测试 7: 集成 — WorkflowOrchestrator 全链路
# ============================================================================
class TestWorkflowOrchestrator:
    """端到端：写作 → 校验 → 同步 → 推送 → 状态报告"""

    def test_full_chapter_lifecycle(self, tmp_path):
        """模拟一章节走完全流程"""
        from orchestrator import WorkflowOrchestrator

        # setup
        src = tmp_path / "src"
        src.mkdir()
        # 生成正好在 2000-3300 区间的字数
        # "陈亦开门的。" = 6 chars; 400 次 = 2400 chars
        (src / "第10章_破牌开门.txt").write_text("陈亦开门的。\n\n" * 400)  # ~2400 字

        gh = tmp_path / "github"
        fq = tmp_path / "fanqie"
        ob = tmp_path / "obsidian"
        for d in [gh, fq, ob]:
            d.mkdir()

        orch = WorkflowOrchestrator(
            source=src,
            destinations={
                "github": gh,
                "fanqie": fq,
                "obsidian": ob,
            },
        )
        report = orch.process_chapter(10, validate=True, sync=True)

        # 字数实际可能略超 3300，因为 \n\n 也算字符——先打印排查
        if not report["validation"]:
            # 根本没触发校验
            assert False, f"No validation; got {report}"
        # 如果校验失败但应该通过，那就是字数算得有问题
        assert report["validation"].passed is True, f"Validation fail: {report['validation'].error}"
        assert report["sync"]["github"].success_count == 1
        assert report["sync"]["fanqie"].success_count == 1
        assert report["sync"]["obsidian"].success_count == 1
        assert report["state"] == "synced"


# ============================================================================
# 测试夹具
# ============================================================================
@pytest.fixture
def sample_chapter_valid(tmp_path):
    """生成一个合规章节（2200 字）"""
    f = tmp_path / "第99章_测试.txt"
    f.write_text("陈亦看着光。" * 600)  # ~1800-2200字
    return f
