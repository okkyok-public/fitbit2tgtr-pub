"""
Fitbit APIクライアント
睡眠データの取得と認証を処理
"""

import base64
import os
import requests
import secrets
import hashlib
from typing import Dict, List, Optional
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from google.cloud import secretmanager
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config import Config


class FitbitClientError(Exception):
    """Fitbit APIエラー用のカスタム例外"""
    pass


class FitbitClient:
    """Fitbit APIとの通信を行うクライアント"""
    
    BASE_URL = "https://api.fitbit.com"
    OAUTH_URL = f"{BASE_URL}/oauth2/token"
    SLEEP_URL = f"{BASE_URL}/1.2/user/-/sleep/date"
    
    def __init__(self, config: Config):
        """設定でFitbitクライアントを初期化"""
        self.config = config
        self.access_token = config.fitbit_access_token
        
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
        
        # Secret Manager 設定
        self.project_id = os.environ.get('GOOGLE_CLOUD_PROJECT') or os.environ.get('GCP_PROJECT')
        self.secret_name = os.environ.get('SECRET_NAME', 'fitbit-refresh-token')
        self.keep_last = int(os.environ.get('SECRET_KEEP_LAST', '2'))
        self.secret_ttl_seconds = int(os.environ.get('SECRET_MANAGER_TTL_SECONDS', str(6 * 60 * 60)))
        # Secret Manager クライアントとキャッシュ
        self._secret_client = secretmanager.SecretManagerServiceClient()
        self._cached_refresh_token: Optional[str] = None
        self._cached_refresh_token_expiry: Optional[datetime] = None
        # client_idとclient_secretを先に設定
        self.client_id = config.fitbit_client_id
        self.client_secret = config.fitbit_client_secret
        
        # 初期のリフレッシュトークンは環境変数 or Secret Manager から取得
        env_refresh = config.fitbit_refresh_token
        if env_refresh:
            self._set_refresh_token_cache(env_refresh)
        else:
            token = self._get_refresh_token_from_secret_manager()
            if token:
                self._set_refresh_token_cache(token)
        
        # 認証コードが設定されている場合は、それを使用してリフレッシュトークンを生成
        auth_code = config.fitbit_auth_code
        if auth_code and not self._cached_refresh_token:
            import logging
            logger = logging.getLogger(__name__)
            logger.info("🔧 認証コードからリフレッシュトークンを生成中...")
            try:
                self._generate_refresh_token_from_auth_code(auth_code)
            except Exception as e:
                logger.warning(f"認証コードからのトークン生成に失敗しました: {e}")
        
        self.refresh_token = self._cached_refresh_token
        # 初期化時にアクセストークンが未設定/空なら、リフレッシュで取得
        if not self.access_token:
            self.refresh_access_token()

    def _set_refresh_token_cache(self, token: str) -> None:
        self._cached_refresh_token = token
        self._cached_refresh_token_expiry = datetime.now(timezone.utc) + timedelta(seconds=self.secret_ttl_seconds)

    def _access_secret_manager_latest(self) -> Optional[str]:
        if not self.project_id:
            return None
        name = f"projects/{self.project_id}/secrets/{self.secret_name}/versions/latest"
        resp = self._secret_client.access_secret_version(request={"name": name})
        return resp.payload.data.decode("UTF-8")

    def _get_refresh_token_from_secret_manager(self) -> Optional[str]:
        # TTLキャッシュ
        if self._cached_refresh_token and self._cached_refresh_token_expiry and datetime.now(timezone.utc) < self._cached_refresh_token_expiry:
            return self._cached_refresh_token
        try:
            token = self._access_secret_manager_latest()
            if token:
                self._set_refresh_token_cache(token)
            return token
        except Exception:
            return None

    def _ensure_secret_exists(self) -> None:
        if not self.project_id:
            return
        parent = f"projects/{self.project_id}"
        try:
            self._secret_client.create_secret(
                request={
                    "parent": parent,
                    "secret_id": self.secret_name,
                    "secret": {"replication": {"automatic": {}}},
                }
            )
        except Exception:
            pass

    def _save_refresh_token_to_secret_manager(self, new_token: str) -> None:
        if not self.project_id or not new_token:
            return
        self._ensure_secret_exists()
        parent = f"projects/{self.project_id}/secrets/{self.secret_name}"
        self._secret_client.add_secret_version(request={"parent": parent, "payload": {"data": new_token.encode("UTF-8")}})
        self._set_refresh_token_cache(new_token)
        # 最新N件のみ保持
        try:
            self._cleanup_secret_keep_last_n()
        except Exception:
            pass

    def _cleanup_secret_keep_last_n(self) -> None:
        if not self.project_id or self.keep_last <= 0:
            return
        parent = f"projects/{self.project_id}/secrets/{self.secret_name}"
        versions = list(self._secret_client.list_secret_versions(request={"parent": parent}))
        # ENABLEDとDISABLEDを含む作成順でソート（name末尾の番号で数値昇順）
        def version_number(v):
            try:
                return int(v.name.split('/')[-1])
            except Exception:
                return 0
        versions_sorted = sorted(versions, key=version_number)
        # 破棄対象（先頭から古いもの）
        to_destroy = versions_sorted[:-self.keep_last] if len(versions_sorted) > self.keep_last else []
        for v in to_destroy:
            try:
                self._secret_client.destroy_secret_version(request={"name": v.name})
            except Exception:
                continue
    
    def refresh_access_token(self) -> None:
        """リフレッシュトークンを使用してFitbitアクセストークンを更新（自動復旧機能付き）"""
        try:
            # Basic認証ヘッダーを作成
            credentials = base64.b64encode(
                f"{self.client_id}:{self.client_secret}".encode()
            ).decode()
            
            headers = {
                "Authorization": f"Basic {credentials}",
                "Content-Type": "application/x-www-form-urlencoded"
            }
            
            data = {
                "grant_type": "refresh_token",
                "refresh_token": self.refresh_token or self._get_refresh_token_from_secret_manager()
            }
            
            response = self.session.post(self.OAUTH_URL, headers=headers, data=data, timeout=60)
            
            if response.status_code != 200:
                error_response = response.text
                error_msg = f"トークン更新に失敗しました。ステータス: {response.status_code}: {error_response}"
                
                # invalid_grantエラーの検出と自動復旧
                if self._is_invalid_grant_error(error_response):
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.warning("🚨 invalid_grantエラーを検出しました。自動復旧を試行します...")
                    self._attempt_auto_recovery()
                    return
                
                raise FitbitClientError(error_msg)
            
            token_data = response.json()
            
            # トークンを更新
            self.access_token = token_data["access_token"]
            if "refresh_token" in token_data:
                self.refresh_token = token_data["refresh_token"]
                # Secret Manager に保存し、最新N件のみ保持
                self._save_refresh_token_to_secret_manager(self.refresh_token)
            
            # 設定を更新
            self.config.update("FITBIT_ACCESS_TOKEN", self.access_token)
            
        except requests.exceptions.RequestException as e:
            raise FitbitClientError(f"トークン更新中のネットワークエラー: {e}")
        except Exception as e:
            raise FitbitClientError(f"トークン更新中の予期しないエラー: {e}")
    
    def _is_invalid_grant_error(self, error_response: str) -> bool:
        """invalid_grantエラーかどうかを判定"""
        try:
            import json
            error_data = json.loads(error_response)
            errors = error_data.get('errors', [])
            for error in errors:
                if error.get('errorType') == 'invalid_grant':
                    return True
        except Exception:
            pass
        return False
    
    def _attempt_auto_recovery(self) -> None:
        """自動復旧処理：新しい認証コードでリフレッシュトークンを取得"""
        import logging
        logger = logging.getLogger(__name__)
        logger.info("🔄 自動復旧処理を開始します...")
        
        # 環境変数または設定から認証コードを取得
        auth_code = os.environ.get('FITBIT_AUTH_CODE') or self.config.fitbit_auth_code
        if not auth_code:
            logger.error("❌ 自動復旧失敗: FITBIT_AUTH_CODE環境変数が設定されていません")
            logger.error("💡 解決方法:")
            logger.error("   1. .envファイルにFITBIT_AUTH_CODEを設定")
            logger.error("   2. または手動で認証URLにアクセスしてコードを取得")
            logger.error("   3. FITBIT_AUTH_CODE環境変数に設定して再デプロイ")
            self._generate_auth_url()
            raise FitbitClientError("自動復旧失敗: FITBIT_AUTH_CODE環境変数が設定されていません")
        
        try:
            logger.info(f"🔧 認証コード: {auth_code[:10]}... を使用してリフレッシュトークンを取得中")
            
            # 環境変数からcode_verifierを取得（PKCEの整合性を保つため）
            code_verifier = self.config.fitbit_code_verifier
            if not code_verifier:
                logger.error("❌ FITBIT_CODE_VERIFIERが設定されていません")
                raise FitbitClientError("FITBIT_CODE_VERIFIERが設定されていません。認証コード取得時に使用したcode_verifierと同じものを設定してください。")
            
            logger.info(f"🔐 環境変数からcode_verifierを取得: {code_verifier[:10]}...")
            
            # 認証コードをリフレッシュトークンに交換
            token_url = "https://api.fitbit.com/oauth2/token"
            headers = {
                "Content-Type": "application/x-www-form-urlencoded",
                "Authorization": f"Basic {base64.b64encode(f'{self.client_id}:{self.client_secret}'.encode()).decode()}"
            }
            data = {
                "client_id": self.client_id,
                "grant_type": "authorization_code",
                "redirect_uri": "http://localhost:8080/",
                "code": auth_code,
                "code_verifier": code_verifier
            }
            
            response = self.session.post(token_url, headers=headers, data=data, timeout=60)
            response.raise_for_status()
            
            token_data = response.json()
            refresh_token = token_data.get('refresh_token')
            access_token = token_data.get('access_token')
            
            if not refresh_token:
                logger.error("❌ 自動復旧失敗: レスポンスにリフレッシュトークンが含まれていません")
                raise FitbitClientError("自動復旧失敗: レスポンスにリフレッシュトークンが含まれていません")
            
            # Secret Managerに新しいリフレッシュトークンを保存
            self._save_refresh_token_to_secret_manager(refresh_token)
            self.refresh_token = refresh_token
            self.access_token = access_token
            
            # 設定を更新
            self.config.update("FITBIT_ACCESS_TOKEN", access_token)
            self.config.update("FITBIT_REFRESH_TOKEN", refresh_token)
            
            logger.info("✅ 自動復旧成功: 新しいリフレッシュトークンをSecret Managerに保存しました")
            logger.info("💡 ヒント: FITBIT_AUTH_CODEは一度使用後は削除できます")
                
        except requests.exceptions.RequestException as e:
            logger.error(f"❌ 自動復旧失敗: {e}")
            if e.response is not None:
                logger.error(f"Fitbit APIからのエラーレスポンス: {e.response.text}")
            self._generate_auth_url()
            raise FitbitClientError(f"自動復旧失敗: {e}")
        except Exception as e:
            logger.error(f"❌ 自動復旧で予期しないエラー: {e}")
            raise FitbitClientError(f"自動復旧で予期しないエラー: {e}")
    
    def _generate_pkce_pair(self) -> tuple[str, str]:
        """PKCE用のcode_verifierとcode_challengeを生成"""
        # 環境変数から既存のcode_verifierを取得
        existing_verifier = os.environ.get("FITBIT_CODE_VERIFIER")
        
        if existing_verifier:
            # 既存のcode_verifierを使用
            code_verifier = existing_verifier
        else:
            # 新しいcode_verifierを生成
            code_verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode('utf-8').rstrip('=')
        
        # code_challenge: code_verifierのSHA256ハッシュをBase64URLエンコード
        code_challenge = base64.urlsafe_b64encode(
            hashlib.sha256(code_verifier.encode('utf-8')).digest()
        ).decode('utf-8').rstrip('=')
        
        return code_verifier, code_challenge
    
    def _generate_refresh_token_from_auth_code(self, auth_code: str) -> None:
        """認証コードからリフレッシュトークンを生成"""
        import logging
        logger = logging.getLogger(__name__)
        
        try:
            logger.info(f"🔧 認証コード: {auth_code[:10]}... を使用してリフレッシュトークンを取得中")
            
            # 環境変数からcode_verifierを取得（PKCEの整合性を保つため）
            code_verifier = self.config.fitbit_code_verifier
            if not code_verifier:
                logger.error("❌ FITBIT_CODE_VERIFIERが設定されていません")
                raise FitbitClientError("FITBIT_CODE_VERIFIERが設定されていません。認証コード取得時に使用したcode_verifierと同じものを設定してください。")
            
            logger.info(f"🔐 環境変数からcode_verifierを取得: {code_verifier[:10]}...")
            
            # 認証コードをリフレッシュトークンに交換
            token_url = "https://api.fitbit.com/oauth2/token"
            headers = {
                "Content-Type": "application/x-www-form-urlencoded",
                "Authorization": f"Basic {base64.b64encode(f'{self.client_id}:{self.client_secret}'.encode()).decode()}"
            }
            data = {
                "client_id": self.client_id,
                "grant_type": "authorization_code",
                "redirect_uri": "http://localhost:8080/",
                "code": auth_code,
                "code_verifier": code_verifier
            }
            
            response = self.session.post(token_url, headers=headers, data=data, timeout=60)
            response.raise_for_status()
            
            token_data = response.json()
            refresh_token = token_data.get('refresh_token')
            access_token = token_data.get('access_token')
            
            if not refresh_token:
                logger.error("❌ 認証コードからのトークン生成失敗: レスポンスにリフレッシュトークンが含まれていません")
                raise FitbitClientError("認証コードからのトークン生成失敗: レスポンスにリフレッシュトークンが含まれていません")
            
            # Secret Managerに新しいリフレッシュトークンを保存
            self._save_refresh_token_to_secret_manager(refresh_token)
            self.refresh_token = refresh_token
            self.access_token = access_token
            
            # 設定を更新
            self.config.update("FITBIT_ACCESS_TOKEN", access_token)
            self.config.update("FITBIT_REFRESH_TOKEN", refresh_token)
            
            logger.info("✅ 認証コードからリフレッシュトークンの生成が成功しました")
            logger.info("💡 ヒント: FITBIT_AUTH_CODEは一度使用後は削除できます")
                
        except requests.exceptions.RequestException as e:
            logger.error(f"❌ 認証コードからのトークン生成失敗: {e}")
            if e.response is not None:
                logger.error(f"Fitbit APIからのエラーレスポンス: {e.response.text}")
            raise FitbitClientError(f"認証コードからのトークン生成失敗: {e}")
        except Exception as e:
            logger.error(f"❌ 認証コードからのトークン生成で予期しないエラー: {e}")
            raise FitbitClientError(f"認証コードからのトークン生成で予期しないエラー: {e}")
    
    def _generate_auth_url(self) -> None:
        """新しい認証URLを生成してログに出力"""
        import logging
        logger = logging.getLogger(__name__)
        
        if not self.client_id:
            logger.error("❌ Client IDが設定されていません")
            return
        
        # PKCE用のパラメータを生成
        code_verifier, code_challenge = self._generate_pkce_pair()
        
        auth_url = (
            f"https://www.fitbit.com/oauth2/authorize?"
            f"response_type=code&"
            f"client_id={self.client_id}&"
            f"scope=activity+heartrate+profile+sleep+weight&"
            f"redirect_uri=http%3A%2F%2Flocalhost%3A8080%2F&"
            f"code_challenge={code_challenge}&"
            f"code_challenge_method=S256"
        )
        
        logger.error("🔗 新しい認証コードを取得してください:")
        logger.error(f"   {auth_url}")
        logger.error("💡 手順:")
        logger.error("   1. 上記URLをブラウザで開く")
        logger.error("   2. Fitbitアカウントでログインしてアクセスを許可")
        logger.error("   3. リダイレクト後のURLから'code'パラメータの値をコピー")
        logger.error("   4. FITBIT_AUTH_CODE環境変数に設定して再デプロイ")
        logger.error(f"🔑 この認証コードにはPKCEパラメータが含まれています")
        logger.error(f"🔐 Code Verifier: {code_verifier}")
        logger.error(f"💡 このCode VerifierをFITBIT_CODE_VERIFIER環境変数に設定してください")
    
    def _get_headers(self) -> Dict[str, str]:
        """Fitbit APIリクエスト用のヘッダーを取得"""
        return {"Authorization": f"Bearer {self.access_token}"}
    
    def get_sleep_data(self, date: str) -> List[Dict]:
        """
        指定された日付の睡眠データを取得
        
        Args:
            date: YYYY-MM-DD形式の日付
            
        Returns:
            その日の睡眠エントリのリスト
            
        Raises:
            FitbitClientError: APIリクエストが失敗した場合
        """
        try:
            url = f"{self.SLEEP_URL}/{date}.json"
            headers = self._get_headers()
            
            response = self.session.get(url, headers=headers, timeout=60)
            
            if response.status_code == 401:
                # トークンが期限切れの可能性があるので、更新を試行
                self.refresh_access_token()
                headers = self._get_headers()
                response = self.session.get(url, headers=headers, timeout=60)
            
            if response.status_code != 200:
                error_msg = f"{date}の睡眠データ取得に失敗しました: {response.status_code} - {response.text}"
                raise FitbitClientError(error_msg)
            
            data = response.json()
            return data.get("sleep", [])
            
        except requests.exceptions.RequestException as e:
            raise FitbitClientError(f"{date}の睡眠データ取得中のネットワークエラー: {e}")
        except Exception as e:
            raise FitbitClientError(f"{date}の睡眠データ取得中の予期しないエラー: {e}")
    
    def get_sleep_data_for_period(self, start_date: datetime, end_date: datetime) -> List[Dict]:
        """
        日付範囲の睡眠データを取得
        
        Args:
            start_date: 開始日（含む）
            end_date: 終了日（含む）
            
        Returns:
            期間内のすべての睡眠エントリのリスト
        """
        all_sleep_data = []
        current_date = start_date
        
        while current_date <= end_date:
            date_str = current_date.strftime("%Y-%m-%d")
            try:
                sleep_data = self.get_sleep_data(date_str)
                all_sleep_data.extend(sleep_data)
            except FitbitClientError as e:
                print(f"警告: {date_str}の睡眠データ取得に失敗しました: {e}")
                # 他の日付を続行
            except Exception as e:
                print(f"警告: {date_str}で予期しないエラーが発生しました: {e}")
                # 他の日付を続行
            
            current_date += timedelta(days=1)
        
        return all_sleep_data
    
    def is_token_valid(self) -> bool:
        """
        テストリクエストを送信して現在のアクセストークンが有効かチェック
        
        Returns:
            トークンが有効な場合はTrue、そうでなければFalse
        """
        try:
            # テスト用に最近の日付を使用
            test_date = (datetime.now(ZoneInfo("Asia/Tokyo")) - timedelta(days=1)).strftime("%Y-%m-%d")
            self.get_sleep_data(test_date)
            return True
        except FitbitClientError:
            return False
