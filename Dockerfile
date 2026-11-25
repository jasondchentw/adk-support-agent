# 把客服 agent 包成 HTTP 服務（ADK 內建的 api_server）。
# 本機：docker build -t adk-support-agent . && docker run -p 8080:8080 -e SUPPORT_AGENT_MODEL=baseline adk-support-agent
# 模型用環境變數選，和本機跑評測一樣：baseline / hosted_vllm/<名稱> / gemini-3.5-flash（預設）
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app
COPY requirements.txt .
# 執行時只需要 ADK 和 LiteLLM；評測和測試用的套件不裝進映像檔
RUN pip install --no-cache-dir "$(grep -E '^google-adk' requirements.txt | sed 's/\[eval\]//')" litellm

# 只放 agent 本身。api_server 會把這個資料夾底下的每個子資料夾當成一個 agent
COPY support_agent/ ./agents/support_agent/

RUN useradd --create-home --uid 10001 app && chown -R app /app
USER app

EXPOSE 8080
# memory://：對話存在記憶體，容器重啟就清空。不寫檔，也不會去連雲端的 session 服務
CMD ["sh", "-c", "exec adk api_server --host 0.0.0.0 --port ${PORT} --session_service_uri memory:// /app/agents"]
