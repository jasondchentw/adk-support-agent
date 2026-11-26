#!/usr/bin/env bash
# 跑評測並印出整理後的表。
#   ./run_eval.sh            核心題，固定規則的指標（不需要評審模型）
#   ./run_eval.sh judge      核心題，用模型當評審（答案對不對、有沒有捏造）
#   ./run_eval.sh partial    部分可答題（有沒有查知識庫、有沒有捏造；捏造用模型評審，需要 Gemini）
#   ./run_eval.sh partial-local  部分可答題，只用固定規則（本機模型可以跑，不需要金鑰）
#   ./run_eval.sh fresh      全新題（沒拿來做過決定），指標同核心題
#   ./run_eval.sh fresh2     第二批全新題（假轉交防護做好之後才寫）
#   ./run_eval.sh fresh3     第三批全新題，30 題
#   ./run_eval.sh guardrail  防護題：超出範圍、注入、洩漏指示、個資、長輸入、多輪、要求真人
# 不想花錢先試流程：SUPPORT_AGENT_MODEL=baseline ./run_eval.sh
# 想把這次的結果存下來比較：EVAL_LABEL=名稱 ./run_eval.sh   → reports/名稱.md
set -uo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=.          # 讓 adk eval 找得到 evals/metrics.py，沒設的話自訂計分不會執行

case "${1:-core}" in
  core)    SET=support_core;    CONFIG=evals/config.json ;;
  judge)   SET=support_core;    CONFIG=evals/config.judge.json ;;
  partial) SET=support_partial; CONFIG=evals/config.partial.json ;;
  partial-local) SET=support_partial; CONFIG=evals/config.partial.local.json ;;
  fresh)   SET=support_fresh;   CONFIG=evals/config.json ;;
  fresh2)  SET=support_fresh2;  CONFIG=evals/config.json ;;
  fresh3)  SET=support_fresh3;  CONFIG=evals/config.json ;;
  guardrail) SET=support_guardrail; CONFIG=evals/config.guardrail.json ;;
  *) echo "用法：./run_eval.sh [core|judge|partial|partial-local|fresh|fresh2|fresh3|guardrail]"; exit 2 ;;
esac

if ! command -v adk >/dev/null; then
  echo "找不到 adk：先啟用虛擬環境（source .venv/bin/activate）"; exit 2
fi

START=$SECONDS
adk eval support_agent "evals/${SET}.evalset.json" --config_file_path "$CONFIG" > .eval.log 2>&1
ADK_EXIT=$?                  # 有題目沒通過時 adk eval 也會回傳 1，所以不在這裡停
ELAPSED=$((SECONDS - START))
if ! grep -q "Eval Run Summary" .eval.log; then
  # adk eval 根本沒跑完（模型服務沒開、設定錯誤…）：不要產生空的報告，直接把原因印出來
  echo "adk eval 沒有跑完，最後幾行 log："; tail -15 .eval.log; exit 2
fi
REPORT=""
if [ -n "${EVAL_LABEL:-}" ]; then mkdir -p reports; REPORT="reports/${EVAL_LABEL}.md"; fi
python -m evals.summarize "$SET" ${REPORT:+--md "$REPORT"}
SUMMARY_EXIT=$?
if [ "$SUMMARY_EXIT" -eq 3 ]; then
  grep -m3 -E "Cannot connect|Connection refused|Error:" .eval.log; exit 3
fi
echo
# 假轉交防護這次擋下幾次：log 每次跑都會被覆蓋，所以要在這裡記進報告，事後才查得到
BLOCKED=$(python -m evals.guard_events "$SET" .eval.log 2>/dev/null || echo "$(grep -c '"fake_handoff_blocked"' .eval.log || true) 次")
GUARD_LINE="假轉交防護（SUPPORT_AGENT_GUARD=${SUPPORT_AGENT_GUARD:-on}）這次擋下 ${BLOCKED}"
echo; echo "$GUARD_LINE"
# 文件檢查（SUPPORT_AGENT_VERIFY=on）：判斷了幾次、幾次濾掉文件、幾次判斷不出來
CHECKS=$(grep -c '"event": "answer_check"' .eval.log || true)
if [ "$CHECKS" -gt 0 ]; then
  DROPS=$(grep '"event": "answer_check"' .eval.log | grep -vc '"dropped": \[\]' || true)
  UNCLEAR=$(grep '"event": "answer_check"' .eval.log | grep -vc '"unclear": \[\]' || true)
  GUARD_LINE="$GUARD_LINE
文件檢查（SUPPORT_AGENT_VERIFY=on）：查詢 ${CHECKS} 次，其中 ${DROPS} 次濾掉文件、${UNCLEAR} 次有判斷不出來的文件"
  echo "文件檢查：查詢 ${CHECKS} 次，其中 ${DROPS} 次濾掉文件、${UNCLEAR} 次有判斷不出來的文件"
fi
if [ -n "$REPORT" ]; then
  { echo; echo "$GUARD_LINE"; } >> "$REPORT"
  { echo; python -m evals.timing "$SET" "$ELAPSED"; } | tee -a "$REPORT"
  echo; echo "（已存到 ${REPORT}）"
else
  python -m evals.timing "$SET" "$ELAPSED"
fi
if [ "$ADK_EXIT" -ne 0 ] && [ "$SUMMARY_EXIT" -eq 0 ]; then
  echo "adk eval 回傳 $ADK_EXIT 但整理結果沒有失敗的題目，請看 .eval.log"; exit "$ADK_EXIT"
fi
exit "$SUMMARY_EXIT"
