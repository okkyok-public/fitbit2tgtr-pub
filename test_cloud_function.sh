#!/bin/bash

# --- 設定 ---
# .envファイルからプロジェクトIDを読み込み
if [ -f .env ]; then
    source .env
fi

# --- 実行コマンド ---
echo "Invoking Cloud Function '$FUNCTION_NAME' in region '$REGION'..."
echo "Note: This requires you to be authenticated with gcloud (gcloud auth login)."

gcloud functions call "$FUNCTION_NAME" \
  --project="$GCP_PROJECT" \
  --region="$REGION"

echo "\nInvocation command sent. Check logs for execution details in the Google Cloud Console."
