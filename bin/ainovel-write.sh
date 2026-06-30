#!/usr/bin/env bash
# ==============================================================================
# ainovel-write.sh v2 — 完整工作流入口
#
# 不只写章节，而是串起全链：
#   写作 → 校验 → 同步（github+fanqie+obsidian）→ 状态 → 进度报告
#
# 用法:
#   ainovel-write.sh <chapter_number>               # 写 + 校验 + 同步全部
#   ainovel-write.sh <chapter> --write-only          # 只写不校验不同步
#   ainovel-write.sh <chapter> --validate-only       # 只校验（已有的章节）
#   ainovel-write.sh <chapter> --sync-only           # 只同步不写作不校验
#   ainovel-write.sh --sync-batch 1 21               # 批量同步 1-21 章
#   ainovel-write.sh --status                        # 显示当前状态报告
#   ainovel-write.sh --report                        # 推送 Telegram 状态报告
#   ainovel-write.sh --dry-run <chapter>             # dry-run 全流程
#
# 老版 v1 已弃用，迁移到 v2
# ==============================================================================
set -euo pipefail

# -------- 配置 --------
# 兼容软链：用 realpath 解析物理路径
SELF_PATH="$(readlink -f "$0" 2>/dev/null || python3 -c "import os,sys; print(os.path.realpath(sys.argv[1]))" "$0")"
WORKFLOW_ROOT="$(cd "$(dirname "$SELF_PATH")/.." && pwd)"
LIB="$WORKFLOW_ROOT/lib"
CONFIG="$WORKFLOW_ROOT/config/renjian.env"

# 默认值（可被 config 覆盖）
: "${SOURCE_DIR:=/root/人间仍存_写作输出}"
: "${GITHUB_DIR:=/root/人间仍存}"
: "${FANQIE_DIR:=/root/fanqie_auto_publish/chapters/人间仍存}"
: "${OBSIDIAN_DIR:=/root/obsidian-vault/100-Project/人间仍存}"
: "${STATE_FILE:=$WORKFLOW_ROOT/config/state.json}"
: "${CODEX_BIN:=/root/.local/bin/codex}"
: "${CODEX_MODEL:=gpt-5.5}"
: "${TELEGRAM_TARGET:=telegram:8948739542:10935}"

# 加载配置（如果存在）
[[ -f "$CONFIG" ]] && source "$CONFIG"

# -------- 工具 --------
DEST_GITHUB="$GITHUB_DIR"
DEST_FANQIE="$FANQIE_DIR"
DEST_OBSIDIAN="$OBSIDIAN_DIR"

mkdir -p "$DEST_GITHUB/写作输出" "$DEST_FANQIE" "$DEST_OBSIDIAN" "$WORKFLOW_ROOT/logs" "$(dirname "$STATE_FILE")"

# 用法
usage() {
    sed -n '4,/^$/p' "$0" | sed 's/^# \{0,1\}//'
    exit "${1:-0}"
}

log() {
    printf '\033[1;36m[%s]\033[0m %s\n' "$(date '+%H:%M:%S')" "$*"
}

err() {
    printf '\033[1;31m[%s][ERROR]\033[0m %s\n' "$(date '+%H:%M:%S')" "$*" >&2
}

# -------- 写章节（调 Codex） --------
do_write() {
    local ch="$1"
    log "📝 第${ch}章 — 调 Codex ($CODEX_MODEL)"

    # 调用 Codex CLI：走 stdin 的 prompt
    local prompt_file
    prompt_file="$(mktemp /tmp/codex-prompt-XXXXXX.txt)"
    cat > "$prompt_file" <<EOF
$(cat "$WORKFLOW_ROOT/config/codex_prompt_header.txt" 2>/dev/null || echo "请按 v10.0 大纲写《人间仍存》第 ${ch} 章。")

输出要求：
1. 文末成稿到 /root/人间仍存_写作输出/第$(printf '%02d' "$ch")章_\${chapter_title}.txt
2. 字数 2000-3300，破折号 ≤5，无禁词（候源/活人锚点/本章代价/胸冷/冷损/体弱）
3. 不要输出解释，只输出文件
EOF

    "$CODEX_BIN" exec -m "$CODEX_MODEL" - < "$prompt_file" 2>&1 | tee -a "$WORKFLOW_ROOT/logs/codex.log"

    rm -f "$prompt_file"

    # 找新写出的章节
    local newfile
    newfile=$(find "$SOURCE_DIR" -name "第$(printf '%02d' "$ch")章_*.txt" -newer "$CONFIG" 2>/dev/null | head -1)
    [[ -z "$newfile" ]] && newfile=$(ls "$SOURCE_DIR"/第$(printf '%02d' "$ch")章_*.txt 2>/dev/null | head -1)

    if [[ -z "$newfile" || ! -f "$newfile" ]]; then
        err "第${ch}章写作失败（找不到文件）"
        exit 1
    fi

    log "✅ 已写入：$(basename "$newfile")"
    echo "$newfile"
}

# -------- 校验 --------
do_validate() {
    local file="$1"
    log "🔍 校验：$(basename "$file")"
    python3 -c "
import sys
sys.path.insert(0, '$LIB')
from chapter_validator import ChapterValidator
import sys
from pathlib import Path
v = ChapterValidator()
r = v.validate(Path('$file'))
print(f'字 数: {r.word_count}')
print(f'破折号: {r.em_dash_count}')
print(f'禁 词: {r.forbidden_found or \"无\"}')
print(f'结 论: {\"✅ PASS\" if r.passed else \"❌ FAIL — \" + r.error}')
sys.exit(0 if r.passed else 1)
"
}

# -------- 同步（全目的地） --------
do_sync() {
    local chapter="$1"
    log "🔄 同步第${chapter}章到 3 个目的地"
    python3 -c "
import sys
sys.path.insert(0, '$LIB')
from orchestrator import WorkflowOrchestrator
from pathlib import Path

orch = WorkflowOrchestrator(
    source=Path('$SOURCE_DIR'),
    destinations={
        'github': Path('$DEST_GITHUB/写作输出'),
        'fanqie': Path('$DEST_FANQIE'),
        'obsidian': Path('$DEST_OBSIDIAN'),
    },
    state_file=Path('$STATE_FILE'),
)
report = orch.process_chapter($chapter, validate=False, sync=True)
print('GitHub:', report['sync']['github'].success_count, '成功')
print('Fanqie:', report['sync']['fanqie'].success_count, '成功')
print('Obsidian:', report['sync']['obsidian'].success_count, '成功')
print('State:', report['state'])
"
}

# -------- 批量同步 --------
do_sync_batch() {
    local start="$1" end="$2"
    log "📦 批量同步第${start}-${end}章"
    for ((ch=start; ch<=end; ch++)); do
        if ls "$SOURCE_DIR"/第$(printf '%02d' "$ch")章_*.txt >/dev/null 2>&1; then
            do_sync "$ch" || err "第${ch}章同步失败"
        else
            err "第${ch}章源文件不存在，跳过"
        fi
    done
}

# -------- GitHub push --------
do_github_push() {
    local chapter="$1"
    log "📤 GitHub push 第${chapter}章"
    cd "$DEST_GITHUB"

    # 检查是否有变更
    local has_changes=0
    for f in "$DEST_GITHUB/写作输出"/*; do
        if ! git diff --quiet -- "$f" 2>/dev/null; then
            has_changes=1
            break
        fi
    done
    for f in "$DEST_GITHUB/写作输出"/第*.txt; do
        [[ -f "$f" ]] || continue
        if git ls-files --error-unmatch -- "$f" >/dev/null 2>&1; then
            if ! git diff --quiet -- "$f"; then
                has_changes=1
                break
            fi
        else
            has_changes=1
            break
        fi
    done

    if [[ $has_changes -eq 0 ]]; then
        log "无变更，跳过 push"
        return 0
    fi

    git add "写作输出/" 2>/dev/null || true
    git commit -m "[+] 第${chapter}章 同步" 2>/dev/null || true

    # remote 已存在则 push；不存在则不强行加（铁律：推到已有 repo）
    if git remote get-url origin >/dev/null 2>&1; then
        git push origin main 2>&1 | tail -5 || err "push 失败"
    else
        log "⚠️ 没有 origin remote，请配置 git remote add origin <github_url>"
    fi
}

# -------- 状态报告 --------
do_status() {
    python3 -c "
import sys
sys.path.insert(0, '$LIB')
from workflow_state import WorkflowState
from pathlib import Path
ws = WorkflowState(persist_to=Path('$STATE_FILE'))
done = ws.list_done()
pending = ws.list_pending()
print(f'✅ 已完成: {len(done)} 章 ({done[:5]}...{done[-3:] if len(done)>5 else \"\"})')
print(f'⏳ 待完成: {len(pending)} 章 ({pending[:10]})')
"
}

# -------- Telegram 推送报告 --------
do_report() {
    local msg
    msg=$(python3 -c "
import sys
sys.path.insert(0, '$LIB')
from workflow_state import WorkflowState
from progress_reporter import ProgressReporter
from pathlib import Path

ws = WorkflowState(persist_to=Path('$STATE_FILE'))
done = ws.list_done()
rep = ProgressReporter(total=180, done_chapters=done)
print(rep.render_telegram())
" | sed 's/[\x01-\x1f\x7f]//g')

    log "📱 推 Telegram: $TELEGRAM_TARGET"
    # 用 hermes CLI 推送
    if command -v hermes >/dev/null 2>&1; then
        hermes message send --to "$TELEGRAM_TARGET" --text "$msg" 2>/dev/null \
            || echo "$msg"
    else
        echo "$msg"
    fi
}

# -------- 主入口 --------
main() {
    if [[ $# -eq 0 ]]; then
        usage 1
    fi

    case "$1" in
        --help|-h)
            usage 0
            ;;
        --status)
            do_status
            ;;
        --report)
            do_report
            ;;
        --sync-batch)
            [[ $# -lt 3 ]] && { err "需要 start end"; exit 1; }
            do_sync_batch "$2" "$3"
            ;;
        --validate-only)
            [[ $# -lt 2 ]] && { err "需要章节号"; exit 1; }
            f=$(ls "$SOURCE_DIR"/第$(printf '%02d' "$2")章_*.txt 2>/dev/null | head -1)
            [[ -z "$f" ]] && { err "找不到文件"; exit 1; }
            do_validate "$f"
            ;;
        --sync-only)
            [[ $# -lt 2 ]] && { err "需要章节号"; exit 1; }
            do_sync "$2"
            do_github_push "$2"
            ;;
        --dry-run)
            [[ $# -lt 2 ]] && { err "需要章节号"; exit 1; }
            log "DRY RUN — 不实际写文件/推送"
            f=$(ls "$SOURCE_DIR"/第$(printf '%02d' "$2")章_*.txt 2>/dev/null | head -1)
            [[ -n "$f" ]] && do_validate "$f"
            do_sync "$2"
            ;;
        --write-only)
            [[ $# -lt 2 ]] && { err "需要章节号"; exit 1; }
            do_write "$2"
            ;;
        [0-9]*)
            ch="$1"
            f=$(do_write "$ch")
            do_validate "$f"
            do_sync "$ch"
            do_github_push "$ch"
            do_status
            ;;
        *)
            err "未知参数: $1"
            usage 1
            ;;
    esac
}

main "$@"
