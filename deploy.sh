#!/bin/bash

# --- 警告 ---
# この方法は、.envファイルから直接シークレットを読み込むため、本番環境では推奨されません。
# Google Secret Managerを使用する方がはるかに安全です。
# ---

# --- デプロイコマンド ---

# .envファイルが存在するか確認
if [ ! -f .env ]; then
    echo "エラー: .envファイルが見つかりません。"
    exit 1
fi

# .envファイルを読み込み、gcloudコマンドの--set-env-varsフラグに渡す形式に変換
# 常に最新の.envファイルを読み込むため、キャッシュを無効化
ENV_VARS=$(grep -v '^#' .env | grep -v '^$' | sed -e 's/"//g' | awk -F= '{printf "%s%s=%s",sep,$1,$2; sep=","}')

# .envファイルから必要な変数を読み込み
source .env

echo "Deploying function '$FUNCTION_NAME' using variables from .env file..."

# Pub/Subトピック名
TOPIC_NAME="fitbit-sync-topic"

# 必要なAPIを有効化（Secret Manager含む）
echo "Enabling required Google APIs..."
gcloud services enable cloudfunctions.googleapis.com --project="$GCP_PROJECT"
gcloud services enable cloudbuild.googleapis.com --project="$GCP_PROJECT"
gcloud services enable pubsub.googleapis.com --project="$GCP_PROJECT"
gcloud services enable secretmanager.googleapis.com --project="$GCP_PROJECT"

# 関数のサービスアカウントにSecret Manager権限を付与
PROJECT_NUMBER=$(gcloud projects describe "$GCP_PROJECT" --format='value(projectNumber)')
SERVICE_ACCOUNT="$PROJECT_NUMBER-compute@developer.gserviceaccount.com"

echo "Granting Secret Manager roles to $SERVICE_ACCOUNT ..."
gcloud projects add-iam-policy-binding "$GCP_PROJECT" \
  --member="serviceAccount:$SERVICE_ACCOUNT" \
  --role="roles/secretmanager.secretAccessor" --quiet

gcloud projects add-iam-policy-binding "$GCP_PROJECT" \
  --member="serviceAccount:$SERVICE_ACCOUNT" \
  --role="roles/secretmanager.secretVersionManager" --quiet

# SECRET_* 既定値を --set-env-vars に追加（存在しない場合のデフォルト）
EXTRA_ENV_VARS=",SECRET_NAME=fitbit-refresh-token,SECRET_KEEP_LAST=2,SECRET_MANAGER_TTL_SECONDS=21600,GOOGLE_CLOUD_PROJECT=$GCP_PROJECT,GCP_PROJECT=$GCP_PROJECT"

# Pub/Subトピックを作成（存在しなければ）
echo "Creating Pub/Sub topic if it doesn't exist..."
gcloud pubsub topics create "$TOPIC_NAME" --project="$GCP_PROJECT" 2>/dev/null || echo "Topic already exists or creation failed"

# デプロイ
echo "Deploying Cloud Function with Pub/Sub trigger..."
gcloud functions deploy "$FUNCTION_NAME" \
  --gen2 \
  --runtime="python312" \
  --project="$GCP_PROJECT" \
  --region="$REGION" \
  --timeout="300" \
  --source="." \
  --entry-point="main_handler" \
  --trigger-topic="$TOPIC_NAME" \
  --set-env-vars="${ENV_VARS}${EXTRA_ENV_VARS}"

if [ $? -eq 0 ]; then
  echo "\n✅ Deployment successful!"
else
  echo "\n❌ Deployment failed."
fi