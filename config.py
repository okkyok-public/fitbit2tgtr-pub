"""
Fitbit2TgglTrackの設定管理モジュール
環境変数の読み込みとバリデーションを処理
"""

import os
from typing import Dict, Optional
from dotenv import load_dotenv


class Config:
    """環境変数と設定を管理する設定クラス"""
    
    def __init__(self):
        """環境変数を読み込んで設定を初期化"""
        load_dotenv()
        self._config = self._load_config()
    
    def _load_config(self) -> Dict[str, Optional[str]]:
        """環境変数から設定を読み込み"""
        config = {
            "FITBIT_CLIENT_ID": os.environ.get("FITBIT_CLIENT_ID"),
            "FITBIT_CLIENT_SECRET": os.environ.get("FITBIT_CLIENT_SECRET"),
            "FITBIT_ACCESS_TOKEN": os.environ.get("FITBIT_ACCESS_TOKEN"),
            "FITBIT_REFRESH_TOKEN": os.environ.get("FITBIT_REFRESH_TOKEN"),
            "FITBIT_AUTH_CODE": os.environ.get("FITBIT_AUTH_CODE"),
            "FITBIT_CODE_VERIFIER": os.environ.get("FITBIT_CODE_VERIFIER"),
            "TOGGL_API_TOKEN": os.environ.get("TOGGL_API_TOKEN"),
            "TOGGL_WORKSPACE_ID": os.environ.get("TOGGL_WORKSPACE_ID"),
            "TOGGL_PROJECT_ID": os.environ.get("TOGGL_PROJECT_ID"),
        }
        return config
    
    def validate_required(self) -> None:
        """必須の環境変数がすべて設定されているかバリデーション"""
        required_vars = [
            "FITBIT_CLIENT_ID",
            "FITBIT_CLIENT_SECRET", 
            "TOGGL_API_TOKEN",
            "TOGGL_PROJECT_ID"
        ]
        
        # FITBIT_REFRESH_TOKENまたはFITBIT_AUTH_CODEのいずれかが必要
        has_refresh_token = bool(self._config.get("FITBIT_REFRESH_TOKEN"))
        has_auth_code = bool(self._config.get("FITBIT_AUTH_CODE"))
        
        # Secret Managerからリフレッシュトークンを確認
        if not has_refresh_token and not has_auth_code:
            try:
                from google.cloud import secretmanager
                project_id = os.environ.get('GOOGLE_CLOUD_PROJECT') or os.environ.get('GCP_PROJECT')
                secret_name = os.environ.get('SECRET_NAME', 'fitbit-refresh-token')
                if project_id:
                    client = secretmanager.SecretManagerServiceClient()
                    name = f"projects/{project_id}/secrets/{secret_name}/versions/latest"
                    resp = client.access_secret_version(request={"name": name})
                    secret_token = resp.payload.data.decode("UTF-8")
                    if secret_token:
                        has_refresh_token = True
                        # Secret Managerから取得したリフレッシュトークンを設定に追加
                        self._config["FITBIT_REFRESH_TOKEN"] = secret_token
            except Exception:
                pass  # Secret Managerからの取得に失敗した場合は無視
        
        if not (has_refresh_token or has_auth_code):
            raise ValueError("FITBIT_REFRESH_TOKENまたはFITBIT_AUTH_CODEのいずれかが必要です")
        
        missing_vars = []
        for var in required_vars:
            if not self._config.get(var):
                missing_vars.append(var)
        
        if missing_vars:
            raise ValueError(f"必須の環境変数が不足しています: {', '.join(missing_vars)}")
    
    def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        """キーで設定値を取得"""
        return self._config.get(key, default)
    
    def update(self, key: str, value: str) -> None:
        """設定値を更新"""
        self._config[key] = value
    
    def to_dict(self) -> Dict[str, Optional[str]]:
        """設定を辞書として返す"""
        return self._config.copy()
    
    @property
    def fitbit_client_id(self) -> str:
        """FitbitクライアントIDを取得"""
        return self._config["FITBIT_CLIENT_ID"]
    
    @property
    def fitbit_client_secret(self) -> str:
        """Fitbitクライアントシークレットを取得"""
        return self._config["FITBIT_CLIENT_SECRET"]
    
    @property
    def fitbit_access_token(self) -> str:
        """Fitbitアクセストークンを取得"""
        return self._config["FITBIT_ACCESS_TOKEN"]
    
    @property
    def fitbit_refresh_token(self) -> str:
        """Fitbitリフレッシュトークンを取得"""
        return self._config["FITBIT_REFRESH_TOKEN"]
    
    @property
    def fitbit_auth_code(self) -> Optional[str]:
        """Fitbit認証コードを取得"""
        return self._config["FITBIT_AUTH_CODE"]
    
    @property
    def fitbit_code_verifier(self) -> Optional[str]:
        """Fitbit PKCE code verifierを取得"""
        return self._config.get("FITBIT_CODE_VERIFIER")
    
    @property
    def toggl_api_token(self) -> str:
        """Toggl APIトークンを取得"""
        return self._config["TOGGL_API_TOKEN"]
    
    @property
    def toggl_workspace_id(self) -> Optional[str]:
        """TogglワークスペースIDを取得"""
        return self._config["TOGGL_WORKSPACE_ID"]
    
    @property
    def toggl_project_id(self) -> str:
        """TogglプロジェクトIDを取得"""
        return self._config["TOGGL_PROJECT_ID"]
