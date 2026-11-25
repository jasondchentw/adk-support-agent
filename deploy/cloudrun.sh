#!/usr/bin/env bash
# 把 agent 和 webhook 部署到 Cloud Run，最後各跑一次冒煙測試。
#
#   PROJECT_ID=你的專案 ./deploy/cloudrun.sh           部署（可以重複執行，已經有的會沿用）
#   PROJECT_ID=你的專案 ./deploy/cloudrun.sh down      刪掉兩個服務（密鑰和服務帳號留著）
#   DRY_RUN=1 PROJECT_ID=x ./deploy/cloudrun.sh        只印出要執行的指令，不連 Google Cloud
#
# 可調：REGION（預設 asia-east1）、DEPLOY_MODEL（預設 gemini-3.5-flash，只接受 gemini-*）、
#       MODEL_LOCATION（預設 global）、SKIP_SMOKE=1（不跑冒煙測試）
#
# 專案要先開好帳單（billing），否則開啟 API 那步就會失敗。
#
# 不需要任何 API 金鑰：agent 用服務帳號呼叫 Gemini，webhook 用服務帳號呼叫 agent，
# webhook 的簽章密鑰在 Secret Manager 產生，不會印出來。
set -euo pipefail

PROJECT_ID=${PROJECT_ID:?請設定 PROJECT_ID，例如 PROJECT_ID=my-project ./deploy/cloudrun.sh}
REGION=${REGION:-asia-east1}
# 不讀 SUPPORT_AGENT_MODEL：本機跑評測時常設成 hosted_vllm/...，部署上去會連不到 localhost
MODEL=${DEPLOY_MODEL:-gemini-3.5-flash}
MODEL_LOCATION=${MODEL_LOCATION:-global}   # gemini-3.5-flash 沒有開在 asia-east1
DRY_RUN=${DRY_RUN:-}

AGENT_SERVICE=support-agent
WEBHOOK_SERVICE=support-webhook
AGENT_SA=support-agent-sa@${PROJECT_ID}.iam.gserviceaccount.com
WEBHOOK_SA=support-webhook-sa@${PROJECT_ID}.iam.gserviceaccount.com
SECRET=webhook-secret

cd "$(dirname "$0")/.."

run() {
  if [[ -n $DRY_RUN ]]; then
    printf '+'; printf ' %q' "$@"; printf '\n'
  else
    "$@"
  fi
}

# 已經存在就跳過；DRY_RUN 時當作都還沒有，把建立的指令全部印出來
exists() {
  [[ -z $DRY_RUN ]] && "$@" >/dev/null 2>&1
}

step() { echo; echo "== $*"; }

die() { echo "錯誤：$*" >&2; exit 1; }

g() { run gcloud --project "$PROJECT_ID" "$@"; }

# IAM 是最終一致：剛建的服務帳號、剛給的權限要幾分鐘才生效（官方文件也這樣寫），
# 失敗就等一下再試。用法：retry 次數 指令...
retry() {
  local _attempts=$1 _try
  shift
  for ((_try = 1; _try <= _attempts; _try++)); do
    if "$@"; then
      return 0
    fi
    [[ -n $DRY_RUN || $_try -eq $_attempts ]] && break
    echo "  可能是權限還在生效，$((_try * 30)) 秒後重試（第 $_try/$_attempts 次失敗）" >&2
    sleep $((_try * 30))
  done
  return 1
}

[[ $MODEL == gemini-* ]] || die "DEPLOY_MODEL 只能是 gemini-*，現在是 $MODEL"

if [[ ${1:-} == down ]]; then
  step "刪掉兩個服務"
  g run services delete "$WEBHOOK_SERVICE" --region "$REGION" --quiet
  g run services delete "$AGENT_SERVICE" --region "$REGION" --quiet
  exit 0
fi

if [[ -z $DRY_RUN ]]; then
  for cmd in gcloud openssl python3; do
    command -v "$cmd" >/dev/null || die "找不到 $cmd"
  done
  gcloud projects describe "$PROJECT_ID" --format 'value(projectId)' >/dev/null ||
    die "讀不到專案 $PROJECT_ID：確認專案 ID 正確，且已經 gcloud auth login"
fi

step "開啟需要的 API"
g services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com \
  aiplatform.googleapis.com secretmanager.googleapis.com iam.googleapis.com

step "服務帳號：每個服務一個，只給需要的權限"
for sa in support-agent-sa support-webhook-sa; do
  exists gcloud --project "$PROJECT_ID" iam service-accounts describe "$sa@$PROJECT_ID.iam.gserviceaccount.com" ||
    g iam service-accounts create "$sa" --display-name "$sa"
done
# agent 只需要呼叫 Gemini
retry 4 g projects add-iam-policy-binding "$PROJECT_ID" --member "serviceAccount:$AGENT_SA" \
  --role roles/aiplatform.user --condition None --quiet --format none

# 用 --source 部署時由 Cloud Build 建映像，新專案要給預設的運算服務帳號建置權限
if [[ -n $DRY_RUN ]]; then
  PROJECT_NUMBER=123456789
else
  PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format 'value(projectNumber)')
fi
retry 4 g projects add-iam-policy-binding "$PROJECT_ID" \
  --member "serviceAccount:$PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --role roles/run.builder --condition None --quiet --format none

step "webhook 的簽章密鑰（Secret Manager 產生，不印出來）"
if ! exists gcloud --project "$PROJECT_ID" secrets describe "$SECRET"; then
  if [[ -n $DRY_RUN ]]; then
    echo "+ openssl rand -hex 32 | gcloud --project $PROJECT_ID secrets create $SECRET --data-file=- --replication-policy automatic"
  else
    openssl rand -hex 32 | tr -d '\n' |
      gcloud --project "$PROJECT_ID" secrets create "$SECRET" --data-file=- --replication-policy automatic
  fi
fi
retry 4 g secrets add-iam-policy-binding "$SECRET" --member "serviceAccount:$WEBHOOK_SA" \
  --role roles/secretmanager.secretAccessor --condition None --quiet --format none

step "部署 agent（需要登入才能呼叫）"
# 第一次部署時，上面給 Cloud Build 的權限可能還沒生效，建置會失敗；等一下再試一次
retry 2 g run deploy "$AGENT_SERVICE" --source . --region "$REGION" --quiet \
  --no-allow-unauthenticated \
  --service-account "$AGENT_SA" \
  --set-env-vars "SUPPORT_AGENT_MODEL=$MODEL,GOOGLE_GENAI_USE_ENTERPRISE=1,GOOGLE_CLOUD_PROJECT=$PROJECT_ID,GOOGLE_CLOUD_LOCATION=$MODEL_LOCATION" \
  --memory 1Gi --cpu 1 --timeout 300 --concurrency 10 --max-instances 2

if [[ -n $DRY_RUN ]]; then
  AGENT_URL=https://$AGENT_SERVICE-example.a.run.app
else
  AGENT_URL=$(gcloud --project "$PROJECT_ID" run services describe "$AGENT_SERVICE" --region "$REGION" --format 'value(status.url)')
fi
echo "agent：$AGENT_URL"

# 只有 webhook 的服務帳號可以呼叫 agent
retry 4 g run services add-iam-policy-binding "$AGENT_SERVICE" --region "$REGION" \
  --member "serviceAccount:$WEBHOOK_SA" --role roles/run.invoker --quiet --format none

step "部署 webhook（公開，靠簽章擋假冒；去重存在記憶體，只開一台）"
g run deploy "$WEBHOOK_SERVICE" --source webhook --region "$REGION" --quiet \
  --allow-unauthenticated \
  --service-account "$WEBHOOK_SA" \
  --set-secrets "WEBHOOK_SECRET=$SECRET:latest" \
  --set-env-vars "AGENT_URL=$AGENT_URL,AGENT_AUTH=google,AGENT_TIMEOUT=120s" \
  --memory 256Mi --cpu 1 --timeout 180 --max-instances 1

if [[ -n $DRY_RUN ]]; then
  WEBHOOK_URL=https://$WEBHOOK_SERVICE-example.a.run.app
else
  WEBHOOK_URL=$(gcloud --project "$PROJECT_ID" run services describe "$WEBHOOK_SERVICE" --region "$REGION" --format 'value(status.url)')
fi
echo "webhook：$WEBHOOK_URL"

if [[ -n ${SKIP_SMOKE:-} ]]; then
  exit 0
fi

step "冒煙測試：agent（用你自己的身分登入呼叫）"
if [[ -n $DRY_RUN ]]; then
  echo "+ python3 deploy/smoke_test.py --url $AGENT_URL --token \$(gcloud auth print-identity-token)"
else
  python3 deploy/smoke_test.py --url "$AGENT_URL" --token "$(gcloud auth print-identity-token)"
fi

step "冒煙測試：webhook → agent"
if [[ -n $DRY_RUN ]]; then
  echo "+ WEBHOOK_SECRET=\$(gcloud secrets versions access latest --secret $SECRET) python3 deploy/webhook_smoke.py --url $WEBHOOK_URL"
else
  WEBHOOK_SECRET=$(gcloud --project "$PROJECT_ID" secrets versions access latest --secret "$SECRET") \
    python3 deploy/webhook_smoke.py --url "$WEBHOOK_URL"
fi
