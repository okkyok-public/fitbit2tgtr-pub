"""
Fitbit2TgglTrack同期サービスのユニットテスト
実行方法: python -m pytest test_sync.py -v
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from config import Config
from sync_service import SyncService, SyncServiceError
from fitbit_client import FitbitClientError
from toggl_client import TogglClientError


class TestSyncService:
    """SyncServiceのテストケース"""
    
    @pytest.fixture
    def mock_config(self):
        """モック設定を作成"""
        config = Mock(spec=Config)
        config.fitbit_client_id = "test_client_id"
        config.fitbit_client_secret = "test_client_secret"
        config.fitbit_access_token = "test_access_token"
        config.fitbit_refresh_token = "test_refresh_token"
        config.toggl_api_token = "test_toggl_token"
        config.toggl_workspace_id = "test_workspace_id"
        config.toggl_project_id = "test_project_id"
        return config
    
    @pytest.fixture
    def sync_service(self, mock_config):
        """モックされた依存関係でSyncServiceインスタンスを作成"""
        with patch('sync_service.FitbitClient'), patch('sync_service.TogglClient'):
            return SyncService(mock_config)
    
    def test_sync_sleep_data_success(self, sync_service):
        """睡眠データ同期の成功をテスト"""
        # クライアントメソッドをモック
        sync_service.toggl_client.delete_entries_with_tag.return_value = 2
        sync_service.fitbit_client.get_sleep_data_for_period.return_value = [
            {
                "startTime": "2024-01-01T22:00:00+09:00",
                "endTime": "2024-01-02T06:00:00+09:00",
                "isMainSleep": True
            },
            {
                "startTime": "2024-01-02T13:00:00+09:00",
                "endTime": "2024-01-02T14:00:00+09:00",
                "isMainSleep": False
            }
        ]
        sync_service.toggl_client.check_duplicate_entry.return_value = False
        sync_service.toggl_client.create_time_entry.return_value = True
        
        # プライベートメソッドをモック
        sync_service._parse_sleep_entry_time = Mock(side_effect=lambda x: datetime.fromisoformat(x))
        
        # テストを実行
        result = sync_service.sync_sleep_data(days_back=1)
        
        # アサーション
        assert result["deleted_entries"] == 2
        assert result["posted_entries"] == 2
        assert result["total_processed"] == 4
        
        # メソッド呼び出しを検証
        sync_service.toggl_client.delete_entries_with_tag.assert_called_once()
        sync_service.fitbit_client.get_sleep_data_for_period.assert_called_once()
        assert sync_service.toggl_client.create_time_entry.call_count == 2
    
    def test_sync_sleep_data_no_data(self, sync_service):
        """睡眠データが利用できない場合の同期をテスト"""
        sync_service.toggl_client.delete_entries_with_tag.return_value = 0
        sync_service.fitbit_client.get_sleep_data_for_period.return_value = []
        
        result = sync_service.sync_sleep_data(days_back=1)
        
        assert result["deleted_entries"] == 0
        assert result["posted_entries"] == 0
        assert result["total_processed"] == 0
    
    def test_sync_sleep_data_duplicate_entries(self, sync_service):
        """重複エントリがある場合の同期をテスト"""
        sync_service.toggl_client.delete_entries_with_tag.return_value = 1
        sync_service.fitbit_client.get_sleep_data_for_period.return_value = [
            {
                "startTime": "2024-01-01T22:00:00+09:00",
                "endTime": "2024-01-02T06:00:00+09:00",
                "isMainSleep": True
            }
        ]
        sync_service.toggl_client.check_duplicate_entry.return_value = True  # 重複が見つかった
        sync_service._parse_sleep_entry_time = Mock(side_effect=lambda x: datetime.fromisoformat(x))
        
        result = sync_service.sync_sleep_data(days_back=1)
        
        assert result["deleted_entries"] == 1
        assert result["posted_entries"] == 0  # 重複のため投稿されない
        assert result["total_processed"] == 1
    
    def test_sync_sleep_data_fitbit_error(self, sync_service):
        """Fitbit APIがエラーを返す場合の同期をテスト"""
        sync_service.toggl_client.delete_entries_with_tag.return_value = 1
        sync_service.fitbit_client.get_sleep_data_for_period.side_effect = FitbitClientError("API Error")
        
        result = sync_service.sync_sleep_data(days_back=1)
        
        assert result["deleted_entries"] == 1
        assert result["posted_entries"] == 0  # エラーが発生
        assert result["total_processed"] == 1
    
    def test_validate_configuration_success(self, sync_service):
        """設定バリデーションの成功をテスト"""
        sync_service.fitbit_client.is_token_valid.return_value = True
        sync_service.toggl_client.get_workspace_id.return_value = "test_workspace"
        
        result = sync_service.validate_configuration()
        
        assert result is True
    
    def test_validate_configuration_invalid_fitbit_token(self, sync_service):
        """無効なFitbitトークンでの設定バリデーションをテスト"""
        sync_service.fitbit_client.is_token_valid.return_value = False
        
        result = sync_service.validate_configuration()
        
        assert result is False
    
    def test_validate_configuration_toggl_error(self, sync_service):
        """Toggl APIエラーでの設定バリデーションをテスト"""
        sync_service.fitbit_client.is_token_valid.return_value = True
        sync_service.toggl_client.get_workspace_id.side_effect = TogglClientError("API Error")
        
        result = sync_service.validate_configuration()
        
        assert result is False


class TestConfig:
    """Configクラスのテストケース"""
    
    def test_config_validation_missing_vars(self):
        """不足している変数での設定バリデーションをテスト"""
        with patch.dict('os.environ', {}, clear=True):
            config = Config()
            with pytest.raises(ValueError, match="必須の環境変数が不足しています"):
                config.validate_required()
    
    def test_config_validation_success(self):
        """設定バリデーションの成功をテスト"""
        env_vars = {
            "FITBIT_CLIENT_ID": "test_id",
            "FITBIT_CLIENT_SECRET": "test_secret",
            "FITBIT_REFRESH_TOKEN": "test_refresh",
            "TOGGL_API_TOKEN": "test_toggl",
            "TOGGL_PROJECT_ID": "test_project"
        }
        
        with patch.dict('os.environ', env_vars):
            config = Config()
            # 例外が発生しないはず
            config.validate_required()
    
    def test_config_properties(self):
        """設定プロパティアクセスをテスト"""
        env_vars = {
            "FITBIT_CLIENT_ID": "test_id",
            "FITBIT_CLIENT_SECRET": "test_secret",
            "FITBIT_REFRESH_TOKEN": "test_refresh",
            "TOGGL_API_TOKEN": "test_toggl",
            "TOGGL_WORKSPACE_ID": "test_workspace",
            "TOGGL_PROJECT_ID": "test_project"
        }
        
        with patch.dict('os.environ', env_vars):
            config = Config()
            
            assert config.fitbit_client_id == "test_id"
            assert config.fitbit_client_secret == "test_secret"
            # アクセストークンは必須ではないため、存在してもよいが未設定でもよい
            assert config.fitbit_refresh_token == "test_refresh"
            assert config.toggl_api_token == "test_toggl"
            assert config.toggl_workspace_id == "test_workspace"
            assert config.toggl_project_id == "test_project"


if __name__ == "__main__":
    # 直接実行された場合はテストを実行
    pytest.main([__file__, "-v"])
