"""
FitbitからToggl Trackへの統合の同期サービス
睡眠データの同期のメインビジネスロジックを処理
"""

import logging
from typing import Dict, List, Tuple
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from config import Config
from fitbit_client import FitbitClient, FitbitClientError
from toggl_client import TogglClient, TogglClientError


class SyncServiceError(Exception):
    """同期サービスエラー用のカスタム例外"""
    pass


class SyncService:
    """Fitbit睡眠データをToggl Trackに同期するサービス"""
    
    def __init__(self, config: Config):
        """設定で同期サービスを初期化"""
        self.config = config
        self.fitbit_client = FitbitClient(config)
        self.toggl_client = TogglClient(config)
        self.logger = self._setup_logging()
    
    def _setup_logging(self) -> logging.Logger:
        """ログ設定をセットアップ"""
        logger = logging.getLogger(__name__)
        logger.setLevel(logging.INFO)
        
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        
        return logger
    
    def sync_sleep_data(self, days_back: int = 3) -> Dict[str, int]:
        """
        FitbitからToggl Trackに睡眠データを同期
        
        Args:
            days_back: 同期する過去の日数（デフォルト: 3）
            
        Returns:
            同期統計を含む辞書
            
        Raises:
            SyncServiceError: 同期が失敗した場合
        """
        try:
            self.logger.info(f"過去{days_back}日間の睡眠データ同期を開始")
            
            # 時間範囲を計算（JSTのカレンダー日境界で統一: [start_time, end_time)）
            jst = ZoneInfo("Asia/Tokyo")
            now_jst = datetime.now(jst)
            today_jst = now_jst.date()
            # 開始は days_back 日前の 00:00 JST、終了は 翌日 00:00 JST（排他的）
            start_time = datetime.combine(today_jst - timedelta(days=days_back), datetime.min.time(), tzinfo=jst)
            end_time = datetime.combine(today_jst + timedelta(days=1), datetime.min.time(), tzinfo=jst)
            
            self.logger.info(f"処理期間(半開区間): {start_time.strftime('%Y-%m-%d %H:%M')} から {end_time.strftime('%Y-%m-%d %H:%M')} (end exclusive)")
            
            # ステップ1: 既存のfitbitタグ付きエントリを削除
            self.logger.info("ステップ1: Toggl Trackから既存のfitbitタグ付きエントリを削除中...")
            deleted_count = self._delete_existing_entries(start_time, end_time)
            self.logger.info(f"{deleted_count}個の既存fitbitエントリを削除しました")
            
            # ステップ2: 新しい睡眠データを取得して投稿
            self.logger.info("ステップ2: Fitbitから新しい睡眠データを取得して投稿中...")
            posted_count = self._post_sleep_data(start_time, end_time)
            self.logger.info(f"{posted_count}個の新しい睡眠エントリを投稿しました")
            
            result = {
                "deleted_entries": deleted_count,
                "posted_entries": posted_count,
                "total_processed": deleted_count + posted_count
            }
            
            self.logger.info(f"同期が正常に完了しました: {result}")
            return result
            
        except Exception as e:
            error_msg = f"同期に失敗しました: {e}"
            self.logger.error(error_msg)
            raise SyncServiceError(error_msg)
    
    def _delete_existing_entries(self, start_time: datetime, end_time: datetime) -> int:
        """
        Delete existing fitbit-tagged entries from Toggl Track.
        
        Args:
            start_time: Start of time range
            end_time: End of time range
            
        Returns:
            Number of entries deleted
        """
        try:
            return self.toggl_client.delete_entries_with_tag(start_time, end_time, "fitbit")
        except TogglClientError as e:
            self.logger.error(f"Error deleting existing entries: {e}")
            return 0
    
    def _post_sleep_data(self, start_time: datetime, end_time: datetime) -> int:
        """
        Fetch sleep data from Fitbit and post to Toggl Track.
        
        Args:
            start_time: Start of time range
            end_time: End of time range
            
        Returns:
            Number of entries posted
        """
        try:
            # Get sleep data for the period（Fitbit取得は日単位のため、終了は前日までを含める）
            fitbit_end_for_fetch = end_time - timedelta(days=1)
            sleep_entries = self.fitbit_client.get_sleep_data_for_period(start_time, fitbit_end_for_fetch)
            
            if not sleep_entries:
                self.logger.info("No sleep data found for the period")
                return 0
            
            posted_count = 0
            
            for entry in sleep_entries:
                try:
                    # Check if entry is within our time range
                    entry_start = self._parse_sleep_entry_time(entry["startTime"])
                    # end_time は排他的
                    if not (start_time <= entry_start < end_time):
                        self.logger.debug(f"Skipping entry outside time range: {entry_start.isoformat()}")
                        continue
                    
                    # Post to Toggl if not duplicate
                    if self._post_sleep_entry(entry):
                        posted_count += 1
                        
                except Exception as e:
                    self.logger.error(f"Error processing sleep entry: {e}")
                    continue
            
            return posted_count
            
        except FitbitClientError as e:
            self.logger.error(f"Error fetching sleep data: {e}")
            return 0
        except Exception as e:
            self.logger.error(f"Unexpected error posting sleep data: {e}")
            return 0
    
    def _parse_sleep_entry_time(self, time_str: str) -> datetime:
        """
        Parse sleep entry time string to datetime object.
        
        Args:
            time_str: Time string from Fitbit API
            
        Returns:
            Parsed datetime object in JST timezone
        """
        jst = ZoneInfo("Asia/Tokyo")
        s = time_str
        # 'Z' を +00:00 に正規化
        if isinstance(s, str) and s.endswith('Z'):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        # tzinfo が無ければJSTを付与、あればJSTへ変換
        if dt.tzinfo is None:
            return dt.replace(tzinfo=jst)
        return dt.astimezone(jst)
    
    def _post_sleep_entry(self, sleep_entry: Dict) -> bool:
        """
        単一の睡眠エントリをToggl Trackに投稿
        
        Args:
            sleep_entry: Fitbitからの睡眠エントリデータ
            
        Returns:
            投稿が成功した場合はTrue、そうでなければFalse
        """
        try:
            # 時間を解析
            start_time_jst = self._parse_sleep_entry_time(sleep_entry["startTime"])
            end_time_jst = self._parse_sleep_entry_time(sleep_entry["endTime"])
            duration_seconds = int((end_time_jst - start_time_jst).total_seconds())
            
            # 睡眠タイプを判定
            is_main_sleep = sleep_entry.get("isMainSleep", False)
            sleep_type = "Sleep" if is_main_sleep else "Nap"
            
            # 重複をチェック（複数の方法で）
            if self._check_duplicate_with_multiple_methods(start_time_jst, end_time_jst, sleep_type):
                self.logger.info(f"重複エントリが見つかりました、スキップ: {sleep_type} at {start_time_jst.isoformat()}")
                return False
            
            # タグを作成
            tags = ["sleep", "fitbit"]
            if is_main_sleep:
                tags.append("main-sleep")
            else:
                tags.append("nap")
            
            # 重複防止のための external_id をUTC基準で正規化
            start_time_utc = start_time_jst.astimezone(ZoneInfo("UTC"))
            external_id = f"fitbit-sleep:{sleep_type}:{start_time_utc.isoformat()}"
            
            # Togglに投稿（external_idでの重複排除）
            return self.toggl_client.create_time_entry(
                description=sleep_type,
                start_time=start_time_jst,
                duration_seconds=duration_seconds,
                tags=tags,
                external_id=external_id
            )
            
        except Exception as e:
            self.logger.error(f"睡眠エントリの投稿中にエラーが発生しました: {e}")
            return False
    
    def _check_duplicate_with_multiple_methods(self, start_time: datetime, end_time: datetime, description: str) -> bool:
        """
        複数の方法で重複チェックを実行
        
        Args:
            start_time: チェックするエントリの開始時間
            end_time: チェックするエントリの終了時間
            description: マッチする説明
            
        Returns:
            重複が見つかった場合はTrue、そうでなければFalse
        """
        try:
            # 方法1: Toggl APIを使用した重複チェック
            if self.toggl_client.check_duplicate_entry(start_time, end_time, description):
                return True
            
            # 方法2: より広い範囲での重複チェック（前後1時間）
            extended_start = start_time - timedelta(hours=1)
            extended_end = end_time + timedelta(hours=1)
            
            if self.toggl_client.check_duplicate_entry(extended_start, extended_end, description):
                return True
            
            return False
            
        except Exception as e:
            self.logger.warning(f"重複チェック中にエラーが発生しました: {e}")
            # エラーが発生した場合は、安全のため重複なしとみなす
            return False
    
    def validate_configuration(self) -> bool:
        """
        必要な設定がすべて利用可能かバリデーション
        
        Returns:
            設定が有効な場合はTrue、そうでなければFalse
        """
        try:
            self.config.validate_required()
            
            # Fitbit接続をテスト
            if not self.fitbit_client.is_token_valid():
                self.logger.warning("Fitbitトークンが無効のようです")
                return False
            
            # Toggl接続をテスト
            try:
                self.toggl_client.get_workspace_id()
            except TogglClientError:
                self.logger.warning("Toggl APIに接続できませんでした")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"設定のバリデーションに失敗しました: {e}")
            return False
