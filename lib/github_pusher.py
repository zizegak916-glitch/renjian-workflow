"""
GitHub 推送器 — 本地 git repo → 远端

强制铁律:
- 推到已有 repo，别新建
- "替换" = 推送覆盖 GitHub 上原有文件
- 没变更不应该创建空 commit
"""
import subprocess
from pathlib import Path
from dataclasses import dataclass


@dataclass
class PushResult:
    success: bool
    commit_sha: str = ""
    skipped: bool = False
    error: str = ""


class GitHubPusher:
    def __init__(self, local_repo: Path, remote_url: str, branch: str = "main"):
        self.local_repo = Path(local_repo)
        self.remote_url = remote_url
        self.branch = branch

    def commit_and_push(self, files: list, message: str, author_email: str = "hermes@local",
                         author_name: str = "Hermes Agent") -> PushResult:
        repo = self.local_repo

        # 1. 确保本地有 git 身份
        self._run(["git", "config", "user.email", author_email], cwd=repo)
        self._run(["git", "config", "user.name", author_name], cwd=repo)

        # 2. add files
        for f in files:
            self._run(["git", "add", f], cwd=repo)

        # 3. 检查是否有 staged 变更
        diff_result = self._run(
            ["git", "diff", "--cached", "--name-only"], cwd=repo, capture=True
        )
        if not diff_result.strip():
            return PushResult(success=True, skipped=True, error="no changes")

        # 4. commit
        self._run(["git", "commit", "-m", message], cwd=repo)

        # 5. push
        try:
            push_result = self._run(
                ["git", "push", "-u", "origin", self.branch],
                cwd=repo, capture=True,
            )
        except Exception as e:
            return PushResult(success=False, error=str(e))

        # 6. 取 commit sha
        sha_result = self._run(
            ["git", "rev-parse", "HEAD"], cwd=repo, capture=True
        )
        sha = sha_result.strip()

        return PushResult(success=True, commit_sha=sha)

    def _run(self, cmd, cwd=None, capture=False):
        if capture:
            return subprocess.run(
                cmd, cwd=str(cwd), check=True,
                capture_output=True, text=True,
            ).stdout
        else:
            subprocess.run(cmd, cwd=str(cwd), check=True, capture_output=True, text=True)
            return ""
