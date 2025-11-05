#!/bin/bash

# --- 設定 ---
GCP_PROJECT="${GCP_PROJECT:-your-project-id-here}"
REGION="asia-northeast2"
TOPIC_NAME="fitbit-sync-topic"
JOB_NAME_2AM="fitbit-sync-2am"
JOB_NAME_10AM="fitbit-sync-10am"
JOB_NAME_6PM="fitbit-sync-6pm"

echo "Updating Cloud Scheduler jobs for Fitbit2TgglTrack..."

# Cloud Scheduler APIを有効化
echo "Enabling Cloud Scheduler API..."
gcloud services enable cloudscheduler.googleapis.com --project="$GCP_PROJECT" --quiet

# 既存のジョブを確認
echo "Checking existing jobs..."
gcloud scheduler jobs list --project="$GCP_PROJECT" --location="$REGION" --format="table(ID,SCHEDULE,STATE)"

# 既存のジョブを削除（タイムアウト付き）
echo "Removing existing jobs..."
timeout 30s gcloud scheduler jobs delete "$JOB_NAME_2AM" \
  --project="$GCP_PROJECT" \
  --location="$REGION" \
  --quiet \
  2>/dev/null || echo "2AM job does not exist or already deleted"

timeout 30s gcloud scheduler jobs delete "$JOB_NAME_10AM" \
  --project="$GCP_PROJECT" \
  --location="$REGION" \
  --quiet \
  2>/dev/null || echo "10AM job does not exist or already deleted"

timeout 30s gcloud scheduler jobs delete "$JOB_NAME_6PM" \
  --project="$GCP_PROJECT" \
  --location="$REGION" \
  --quiet \
  2>/dev/null || echo "6PM job does not exist or already deleted"

timeout 30s gcloud scheduler jobs delete "$JOB_NAME_10PM" \
  --project="$GCP_PROJECT" \
  --location="$REGION" \
  --quiet \
  2>/dev/null || echo "10PM job does not exist or already deleted"

# 午前2時を起点に8時間おき（2:00 / 10:00 / 18:00 JST）
echo "Creating 2:00 AM JST job..."
gcloud scheduler jobs create pubsub "$JOB_NAME_2AM" \
  --project="$GCP_PROJECT" \
  --location="$REGION" \
  --schedule="0 2 * * *" \
  --topic="$TOPIC_NAME" \
  --message-body='{"trigger":"scheduled","time":"2am"}' \
  --time-zone="Asia/Tokyo" \
  --description="Fitbit to Toggl sync - 2:00 AM JST - Last 3 days"

echo "Creating 10:00 AM JST job..."
gcloud scheduler jobs create pubsub "$JOB_NAME_10AM" \
  --project="$GCP_PROJECT" \
  --location="$REGION" \
  --schedule="0 10 * * *" \
  --topic="$TOPIC_NAME" \
  --message-body='{"trigger":"scheduled","time":"10am"}' \
  --time-zone="Asia/Tokyo" \
  --description="Fitbit to Toggl sync - 10:00 AM JST - Last 3 days"

echo "Creating 6:00 PM JST job..."
gcloud scheduler jobs create pubsub "$JOB_NAME_6PM" \
  --project="$GCP_PROJECT" \
  --location="$REGION" \
  --schedule="0 18 * * *" \
  --topic="$TOPIC_NAME" \
  --message-body='{"trigger":"scheduled","time":"6pm"}' \
  --time-zone="Asia/Tokyo" \
  --description="Fitbit to Toggl sync - 6:00 PM JST - Last 3 days"

echo "✅ Scheduler update completed!"
echo ""
echo "📋 Updated jobs (every 8 hours starting from 2:00 AM JST):"
echo "  - $JOB_NAME_2AM: Every day at 2:00 AM JST (processes last 3 days)"
echo "  - $JOB_NAME_10AM: Every day at 10:00 AM JST (processes last 3 days)"
echo "  - $JOB_NAME_6PM: Every day at 6:00 PM JST (processes last 3 days)"
echo ""
echo "🔧 To view jobs:"
echo "  gcloud scheduler jobs list --project=$GCP_PROJECT --location=$REGION"
echo ""
echo "🧪 To test manually:"
echo "  gcloud scheduler jobs run $JOB_NAME_2AM --project=$GCP_PROJECT --location=$REGION"