#!/usr/bin/env bash
# 跑評測並印出整理後的表。
#   ./run_eval.sh            核心題，固定規則的指標（不需要評審模型）
#   ./run_eval.sh judge      核心題，用模型當評審（答案對不對、有沒有捏造）
#   ./run_eval.sh partial    部分可答題（有沒有查知識庫、有沒有捏造）
# 不想花錢先試流程：SUPPORT_AGENT_MODEL=baseline ./run_eval.sh
# 想把這次的結果存下來比較：EVAL_LABEL=名稱 ./run_eval.sh   → reports/名稱.md
set -uo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=.          # 讓 adk eval 找得到 evals/metrics.py，沒設的話自訂計分不會執行

case "${1:-core}" in
  core)    SET=support_core;    CONFIG=evals/config.json ;;
  judge)   SET=support_core;    CONFIG=evals/config.judge.json ;;
  partial) SET=support_partial; CONFIG=evals/config.partial.json ;;
  *) echo "用法：./run_eval.sh [core|judge|partial]"; exit 2 ;;
esac

START=$SECONDS
adk eval support_agent "evals/${SET}.evalset.json" --config_file_path "$CONFIG" > .eval.log 2>&1
ADK_EXIT=$?                  # 有題目沒通過時 adk eval 也會回傳 1，所以不在這裡停
ELAPSED=$((SECONDS - START))
REPORT=""
if [ -n "${EVAL_LABEL:-}" ]; then mkdir -p reports; REPORT="reports/${EVAL_LABEL}.md"; fi
python -m evals.summarize "$SET" ${REPORT:+--md "$REPORT"}
SUMMARY_EXIT=$?
echo
if [ -n "$REPORT" ]; then
  { echo; python -m evals.timing "$SET" "$ELAPSED"; } | tee -a "$REPORT"
  echo; echo "（已存到 ${REPORT}）"
else
  python -m evals.timing "$SET" "$ELAPSED"
fi
if [ "$ADK_EXIT" -ne 0 ] && [ "$SUMMARY_EXIT" -eq 0 ]; then
  echo "adk eval 回傳 $ADK_EXIT 但整理結果沒有失敗的題目，請看 .eval.log"; exit "$ADK_EXIT"
fi
exit "$SUMMARY_EXIT"
