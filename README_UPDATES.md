# Fitbit2TgglTrack 機能追加・改善

## 実装内容

### 1. Toggl Track API重複チェック機能の改善

#### 問題点
- 以前の実装ではToggl API v9の制限により重複チェックが無効化されていた
- 重複エントリーが作成される可能性があった

#### 改善内容
- `toggl_track_to_obsidian`プロジェクトの実装を参考に、より確実な重複チェック機能を実装
- Toggl Reports API v3を使用して期間指定でのエントリー取得
- 時間的重複チェック（前後30分の範囲で検索）
- 睡眠関連のキーワード（sleep, nap）での重複判定

#### 新機能
- `get_toggl_auth_header()`: Toggl API認証ヘッダー生成
- `get_toggl_workspace_id()`: ワークスペースID自動取得
- `get_toggl_entries_for_period()`: 指定期間のエントリー取得
- `check_existing_toggl_entry()`: 改善された重複チェック

### 2. スケジュール変更（午前2時から4時間おき実行）

#### 変更前
- 毎朝10時に1回のみ実行
- 直近24時間分のデータを処理

#### 変更後
- 午前2時から4時間おきに実行（2時、6時、10時、14時、18時、22時）
- 直近3日分のデータを処理

#### メリット
- より頻繁なデータ同期
- より長期間のデータをカバー
- リアルタイムに近いデータ更新

### 3. データ処理期間の最適化

#### 実装内容
- 現在時刻から3日前までの期間を動的に計算
- 期間内の日付のみを処理対象とする
- 各エントリーの開始時刻をチェックして3日間期間内かどうかを判定

#### 処理フロー
1. 現在時刻（JST）を取得
2. 3日前の時刻を計算
3. 期間内の日付を特定
4. 各日付のFitbit睡眠データを取得
5. 3日間期間内のエントリーのみをTogglに投稿

## ファイル構成

### 新規作成ファイル
- `update_scheduler.sh`: 新しいスケジュール設定を適用
- `README_UPDATES.md`: このファイル

### 更新ファイル
- `main.py`: 重複チェック機能と3日間処理の実装
- `setup_scheduler.sh`: 4時間おきスケジュール設定の更新
- `update_scheduler.sh`: 4時間おきスケジュール設定の更新

## 使用方法

### 1. 新しいスケジュール設定の適用
```bash
./update_scheduler.sh
```

### 2. Cloud Functionのデプロイ
```bash
./deploy.sh
```

### 3. 手動テスト
```bash
./test_cloud_function.sh
```

## 環境変数

以下の環境変数が必要です：
- `FITBIT_CLIENT_ID`
- `FITBIT_CLIENT_SECRET`
- `FITBIT_REFRESH_TOKEN`  ← アクセストークンは不要（起動時に自動リフレッシュ）
- `TOGGL_API_TOKEN`
- `TOGGL_WORKSPACE_ID` (オプション、自動取得可能)
- `TOGGL_PROJECT_ID`

## ログ確認

### Cloud Functionのログ
```bash
gcloud functions logs read fitbit2toggltrack --project=fitbit2toggltrack --region=asia-northeast2 --limit=50
```

### スケジューラージョブの確認
```bash
gcloud scheduler jobs list --project=fitbit2toggltrack --location=asia-northeast2
```

## 注意事項

1. **API制限**: Toggl APIにはレート制限があります。重複チェック時は適切な間隔を空けてください。

2. **タイムゾーン**: すべての時刻処理は日本時間（JST）で行われます。

3. **エラーハンドリング**: API接続エラーや認証エラーは適切にログ出力されます。

4. **重複チェック**: 前後30分の範囲で重複をチェックするため、短時間の睡眠エントリーも適切に検出されます。

## 参考実装

この実装は以下のプロジェクトのコードを参考にしています：
- `toggl_track_to_obsidian/sync_toggl_to_obsidian.py`
  - Toggl API v9の認証方法
  - レポートAPI v3の使用方法
  - ワークスペースIDの自動取得
  - エントリー取得のロジック

