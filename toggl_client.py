"""
Toggl Track APIクライアント
タイムエントリの管理、認証、作成、削除、重複チェックを処理
"""

import base64
import requests
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import Config


class TogglClientError(Exception):
    """Toggl APIエラー用のカスタム例外"""
    pass


class TogglClient:
    """Toggl Track APIとの通信を行うクライアント"""
    
    BASE_URL = "https://api.track.toggl.com/api/v9"
    
    def __init__(self, config: Config):
        """設定でTogglクライアントを初期化"""
        self.config = config
        self.api_token = config.toggl_api_token
        self.workspace_id = config.toggl_workspace_id
        self.project_id = config.toggl_project_id
        self._cached_workspace_id = None
        
        # HTTPセッション設定（SSL接続エラー対策）
        self.session = requests.Session()
        retry_strategy = Retry(
            total=5,  # リトライ回数を増加
            backoff_factor=2,  # バックオフ時間を増加
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "PUT", "DELETE", "OPTIONS", "TRACE", "POST"]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        
        # SSL接続の設定を追加
        import ssl
        import urllib3
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        
        # セッションのデフォルト設定
        self.session.verify = True  # SSL証明書の検証を有効にする
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (compatible; Fitbit2TogglTrack/1.0)',
            'Connection': 'keep-alive',
            'Accept-Encoding': 'gzip, deflate',
            'Accept': 'application/json'
        })
    
    def _get_auth_headers(self) -> Dict[str, str]:
        """Toggl APIリクエスト用の認証ヘッダーを取得"""
        auth_string = base64.b64encode(f"{self.api_token}:api_token".encode()).decode("ascii")
        return {
            "Authorization": f"Basic {auth_string}",
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
    
    def get_workspace_id(self) -> str:
        """
        TogglワークスペースIDを取得（キャッシュされた値があれば使用）
        
        Returns:
            ワークスペースID（文字列）
            
        Raises:
            TogglClientError: ワークスペースIDが特定できない場合
        """
        if self._cached_workspace_id:
            return self._cached_workspace_id
        
        # 設定されたワークスペースIDがあれば使用
        if self.workspace_id:
            self._cached_workspace_id = self.workspace_id
            return self._cached_workspace_id
        
        # ユーザーデータから取得を試行
        try:
            me_url = f"{self.BASE_URL}/me"
            headers = self._get_auth_headers()
            response = self.session.get(me_url, headers=headers, timeout=60)
            response.raise_for_status()
            
            user_data = response.json()
            
            # ワークスペースIDの異なるフィールドを試行
            workspace_id = (
                user_data.get('default_workspace_id') or
                user_data.get('default_wid') or
                (user_data.get('workspaces', [{}])[0].get('id') if user_data.get('workspaces') else None)
            )
            
            if workspace_id:
                self._cached_workspace_id = str(workspace_id)
                return self._cached_workspace_id
                
        except Exception as e:
            print(f"警告: ユーザーデータからワークスペースIDを取得できませんでした: {e}")
        
        # フォールバック: ワークスペースリストから取得
        try:
            workspaces_url = f"{self.BASE_URL}/workspaces"
            headers = self._get_auth_headers()
            response = self.session.get(workspaces_url, headers=headers, timeout=60)
            response.raise_for_status()
            
            workspaces = response.json()
            if workspaces and len(workspaces) > 0:
                self._cached_workspace_id = str(workspaces[0]["id"])
                return self._cached_workspace_id
                
        except Exception as e:
            print(f"警告: ワークスペースリストからワークスペースIDを取得できませんでした: {e}")
        
        raise TogglClientError("TogglワークスペースIDを特定できませんでした")
    
    def get_time_entries(self, start_time: datetime, end_time: datetime) -> List[Dict]:
        """
        指定期間のタイムエントリを取得
        
        Args:
            start_time: 時間範囲の開始（タイムゾーン情報付き）
            end_time: 時間範囲の終了（タイムゾーン情報付き）
            
        Returns:
            期間内のタイムエントリのリスト
        """
        try:
            # v9 正式仕様: /me/time_entries に対して start_date / end_date を付与してGET
            entries_url = f"{self.BASE_URL}/me/time_entries"
            params = {
                "start_date": start_time.isoformat(),
                "end_date": end_time.isoformat()
            }
            headers = self._get_auth_headers()
            response = self.session.get(entries_url, headers=headers, params=params, timeout=60)
            
            if response.status_code != 200:
                error_msg = f"タイムエントリの取得に失敗しました: {response.status_code} - {response.text}"
                raise TogglClientError(error_msg)
            
            return response.json()
            
        except requests.exceptions.RequestException as e:
            raise TogglClientError(f"タイムエントリ取得中のネットワークエラー: {e}")
        except Exception as e:
            raise TogglClientError(f"タイムエントリ取得中の予期しないエラー: {e}")
    
    def delete_time_entry(self, entry_id: str) -> bool:
        """
        IDでタイムエントリを削除
        
        Args:
            entry_id: 削除するエントリのID
            
        Returns:
            削除が成功した場合はTrue、そうでなければFalse
        """
        try:
            workspace_id = self.get_workspace_id()
            delete_url = f"{self.BASE_URL}/workspaces/{workspace_id}/time_entries/{entry_id}"
            headers = self._get_auth_headers()
            
            response = self.session.delete(delete_url, headers=headers, timeout=60)
            
            if response.status_code == 200:
                return True
            elif response.status_code == 404:
                print(f"エントリ {entry_id} が見つかりません（既に削除されている可能性があります）")
                return False
            else:
                print(f"エントリ {entry_id} の削除に失敗しました: {response.status_code} - {response.text}")
                return False
                
        except requests.exceptions.RequestException as e:
            print(f"エントリ {entry_id} 削除中のネットワークエラー: {e}")
            return False
        except Exception as e:
            print(f"エントリ {entry_id} 削除中の予期しないエラー: {e}")
            return False
    
    def delete_entries_with_tag(self, start_time: datetime, end_time: datetime, tag: str) -> int:
        """
        指定期間内の特定タグを持つすべてのタイムエントリを削除
        
        Args:
            start_time: 時間範囲の開始
            end_time: 時間範囲の終了
            tag: フィルタリングするタグ
            
        Returns:
            削除されたエントリ数
        """
        try:
            entries = self.get_time_entries(start_time, end_time)
            deleted_count = 0
            
            for entry in entries:
                tags = entry.get("tags", [])
                if tag in tags:
                    entry_id = entry.get("id")
                    if entry_id and self.delete_time_entry(str(entry_id)):
                        deleted_count += 1
                        description = entry.get("description", "Unknown")
                        start_time_str = entry.get("start", "Unknown")
                        print(f"✓ {tag}タグ付きエントリを削除しました: {description} at {start_time_str}")
            
            return deleted_count
            
        except Exception as e:
            print(f"タグ {tag} のエントリ削除中にエラーが発生しました: {e}")
            return 0
    
    def check_duplicate_entry(self, start_time: datetime, end_time: datetime, description: str) -> bool:
        """
        時間範囲内に重複エントリがあるかチェック
        
        Args:
            start_time: チェックするエントリの開始時間
            end_time: チェックするエントリの終了時間
            description: マッチする説明
            
        Returns:
            重複が見つかった場合はTrue、そうでなければFalse
        """
        try:
            # 少し広い範囲で検索（前後30分）
            search_start = start_time - timedelta(minutes=30)
            search_end = end_time + timedelta(minutes=30)
            
            # 重複チェック用に、より効率的な方法を使用
            entries = self._get_recent_entries_with_fallback(search_start, search_end)
            
            for entry in entries:
                entry_start_str = entry.get("start")
                entry_duration = entry.get("duration", 0)
                
                if not entry_start_str:
                    continue
                
                # エントリの開始時間を解析
                if entry_start_str.endswith('Z'):
                    entry_start_str = entry_start_str.replace("Z", "+00:00")
                
                try:
                    entry_start = datetime.fromisoformat(entry_start_str)
                    entry_start_jst = entry_start.astimezone(ZoneInfo("Asia/Tokyo"))
                    entry_end_jst = entry_start_jst + timedelta(seconds=entry_duration)
                    
                    # 時間的重複をチェック
                    if entry_start_jst < end_time and entry_end_jst > start_time:
                        entry_description = entry.get("description", "").lower()
                        if (description.lower() in entry_description or 
                            "sleep" in entry_description or 
                            "nap" in entry_description):
                            print(f"重複エントリを発見: {entry_description} at {entry_start_jst.isoformat()}")
                            return True
                            
                except Exception as e:
                    print(f"エントリ時間の解析エラー: {e}")
                    continue
            
            return False
            
        except Exception as e:
            print(f"重複エントリチェック中にエラーが発生しました: {e}")
            return False
    
    def _get_recent_entries_with_fallback(self, start_time: datetime, end_time: datetime) -> List[Dict]:
        """
        最近のエントリを取得（フォールバック機能付き）
        
        Args:
            start_time: 検索開始時間
            end_time: 検索終了時間
            
        Returns:
            エントリのリスト
        """
        try:
            # まず通常の方法で取得を試行
            return self.get_time_entries(start_time, end_time)
        except TogglClientError as e:
            print(f"通常の取得方法でエラー: {e}")
            # フォールバック: 最近のエントリのみを取得
            try:
                workspace_id = self.get_workspace_id()
                entries_url = f"{self.BASE_URL}/time_entries"
                headers = self._get_auth_headers()
                response = self.session.get(entries_url, headers=headers, timeout=60)
                
                if response.status_code != 200:
                    print(f"フォールバック取得も失敗: {response.status_code}")
                    return []
                
                all_entries = response.json()
                # 最近のエントリのみを返す（最大50件）
                return all_entries[:50]
                
            except Exception as fallback_error:
                print(f"フォールバック取得中にエラー: {fallback_error}")
                return []
    
    def create_time_entry(self, description: str, start_time: datetime, 
                         duration_seconds: int, tags: List[str], external_id: Optional[str] = None) -> bool:
        """
        Togglに新しいタイムエントリを作成
        
        Args:
            description: エントリの説明
            start_time: エントリの開始時間
            duration_seconds: 秒単位の継続時間
            tags: 適用するタグのリスト
            
        Returns:
            作成が成功した場合はTrue、そうでなければFalse
        """
        try:
            workspace_id = self.get_workspace_id()
            url = f"{self.BASE_URL}/workspaces/{workspace_id}/time_entries"
            
            data: Dict[str, object] = {
                "description": description,
                "start": start_time.isoformat(),
                "duration": duration_seconds,
                "workspace_id": int(workspace_id),
                "project_id": int(self.project_id) if self.project_id else None,
                "tags": tags,
                "created_with": "Fitbit2TogglTrack-CloudFunction"
            }
            
            # external_id を付与すると同一IDでの重複作成が409で防止される
            if external_id:
                data["external_id"] = external_id
            
            headers = self._get_auth_headers()
            response = self.session.post(url, headers=headers, json=data, timeout=60)
            
            if response.status_code in [200, 201]:
                print(f"✓ タイムエントリを作成しました: {description} at {start_time.isoformat()}")
                return True
            elif response.status_code == 409:
                # すでに同じ external_id のエントリが存在
                print(f"ℹ︎ 既存のexternal_idで重複作成はスキップ: {external_id}")
                return False
            else:
                print(f"タイムエントリの作成に失敗しました: {response.status_code} - {response.text}")
                return False
                
        except requests.exceptions.RequestException as e:
            print(f"タイムエントリ作成中のネットワークエラー: {e}")
            return False
        except Exception as e:
            print(f"タイムエントリ作成中の予期しないエラー: {e}")
            return False
