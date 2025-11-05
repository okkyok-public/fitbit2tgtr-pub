#!/bin/bash

# --- 設定 ---
TOPIC_NAME="fitbit-sync-topic"

# .envファイルからプロジェクトIDを読み込み
if [ -f .env ]; then
    source .env
fi

echo "Testing Cloud Function via Pub/Sub message..."
echo "Sending message to topic: $TOPIC_NAME"

# Pub/Subメッセージを送信してCloud Functionをトリガー
gcloud pubsub topics publish "$TOPIC_NAME" \
  --project="$GCP_PROJECT" \
  --message='{"trigger":"manual","time":"test"}'

if [ $? -eq 0 ]; then
  echo "✅ Message sent successfully!"
  echo ""
  echo "🔍 To check logs:"
  echo "  gcloud functions logs read fitbit2toggltrack --region=asia-northeast2 --limit=20"
else
  echo "❌ Failed to send message."
fi
