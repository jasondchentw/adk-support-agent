import os
import sys

# 測試一律用規則版模型，不需要金鑰，也不會花錢。要在匯入 agent 之前設定。
os.environ["SUPPORT_AGENT_MODEL"] = "baseline"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
