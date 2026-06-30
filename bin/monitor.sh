#!/usr/bin/env bash
# ==============================================================================
# monitor.sh — 每日进度监控（写作工坊集成）
#
# - 统计已写章数 / 待写章数
# - 检查番茄待发布目录
# - 检查 GitHub 同步状态
# - 推 Telegram 状态报告
#
# 使用: ./monitor.sh [--push]
# ==============================================================================
set -euo pipefail

SELF_PATH="$(readlink -f "$0" 2>/dev/null || python3 -c "import os,sys; print(os.path.realpath(sys.argv[1]))" "$0")"
WORKFLOW_ROOT="$(cd "$(dirname "$SELF_PATH")/.." && pwd)"
PYTHONPATH="$WORKFLOW_ROOT/lib:${PYTHONPATH:-}"
export PYTHONPATH
source "$WORKFLOW_ROOT/config/renjian.env"

DO_PUSH=0
[[ "${1:-}" == "--push" ]] && DO_PUSH=1

# 报告内容
python3 <<EOF
import sys, json
sys.path.insert(0, "$WORKFLOW_ROOT/lib")
from workflow_state import WorkflowState
from progress_reporter import ProgressReporter
from pathlib import Path

ws = WorkflowState(persist_to=Path("$STATE_FILE"))
done = ws.list_done()

rep = ProgressReporter(
    total=180,
    done_chapters=done,
    fanqie_published=[],  # 待手工发布后填
    github_pushed=done,
)
print(rep.render_telegram())
EOF

# 同步状态检查
SOURCE_COUNT=$(find "$SOURCE_DIR" -maxdepth 1 -name "第*章_*.txt" 2>/dev/null | wc -l)
FANQIE_COUNT=$(find "$FANQIE_DIR" -maxdepth 1 -name "第*章_*.txt" 2>/dev/null | wc -l)
GITHUB_COUNT=$(find "$GITHUB_DIR/写作输出" -maxdepth 1 -name "第*章_*.txt" 2>/dev/null | wc -l)

echo ""
echo "📁 同步状态："
echo "  写作输出: $SOURCE_COUNT"
echo "  fanqie:   $FANQIE_COUNT"
echo "  github:   $GITHUB_COUNT"
echo ""

# 推 Telegram（可选）
if [[ $DO_PUSH -eq 1 ]]; then
    MSG=$(cat <<EOF
$(python3 -c "
import sys
sys.path.insert(0, '$WORKFLOW_ROOT/lib')
from workflow_state import WorkflowState
from progress_reporter import ProgressReporter
from pathlib import Path
ws = WorkflowState(persist_to=Path('$STATE_FILE'))
rep = ProgressReporter(total=180, done_chapters=ws.list_done())
print(rep.render_telegram())
")
同步：写作输出=$SOURCE_COUNT / fanqie=$FANQIE_COUNT / github=$GITHUB_COUNT
EOF
)
    if command -v hermes >/dev/null 2>&1; then
        hermes message send --to "$TELEGRAM_TARGET" --text "$MSG" 2>/dev/null \
            || echo "[unpush] $MSG" || true
    fi
fi
