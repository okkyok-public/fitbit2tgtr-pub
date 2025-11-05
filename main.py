"""
Fitbit2TgglTrack Cloud Functionのメインエントリーポイント
モジュラーアーキテクチャを使用してリファクタリング済み
"""

import logging
from datetime import datetime, timezone, timedelta
from config import Config
from sync_service import SyncService, SyncServiceError

# 日本時間タイムゾーン設定
JST = timezone(timedelta(hours=9))

# ログ設定（日本時間対応）
class JSTFormatter(logging.Formatter):
    def formatTime(self, record, datefmt=None):
        dt = datetime.fromtimestamp(record.created, JST)
        if datefmt:
            return dt.strftime(datefmt)
        return dt.strftime('%Y-%m-%d %H:%M:%S JST')


def main_handler(cloud_event=None, context=None):
    """
    Pub/SubとHTTPトリガーの両方に対応するCloud Functionエントリーポイント
    
    Args:
        cloud_event: Pub/Subイベントデータ（Pub/Subトリガー用）
        context: Cloud Functionコンテキスト（Gen2関数用）
        
    Returns:
        HTTPレスポンス用の（メッセージ、ステータスコード）のタプル
    """
    # ログ設定（日本時間対応）
    logger = logging.getLogger(__name__)
    logger.setLevel(logging.INFO)
    
    # 既存のハンドラーをクリア
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    
    # 新しいハンドラーを追加
    handler = logging.StreamHandler()
    formatter = JSTFormatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    
    try:
        logger.info("Fitbit2TgglTrack同期を開始")
        
        # 設定を初期化
        config = Config()
        config.validate_required()
        
        # 同期サービスを初期化
        sync_service = SyncService(config)
        
        # 設定と接続をバリデーション
        logger.info("設定と接続をバリデーション中...")
        if not sync_service.validate_configuration():
            error_msg = "設定のバリデーションに失敗しました"
            logger.error(error_msg)
            logger.error("💡 解決方法:")
            logger.error("   1. python get_auth_code.py を実行して認証コードを取得")
            logger.error("   2. 環境変数を確認してください")
            return error_msg, 400
        
        logger.info("✅ 設定と接続のバリデーションが成功しました")
        
        # 同期を実行
        logger.info("睡眠データの同期を開始...")
        result = sync_service.sync_sleep_data(days_back=3)
        
        # 結果をログ出力
        logger.info(f"同期が正常に完了しました: {result}")
        
        message = (
            f"同期が正常に完了しました - "
            f"{result['deleted_entries']}個のエントリを削除、"
            f"{result['posted_entries']}個の新しいエントリを投稿"
        )
        
        return message, 200
        
    except SyncServiceError as e:
        error_msg = f"同期サービスエラー: {e}"
        logger.error(error_msg)
        return error_msg, 500
        
    except Exception as e:
        error_msg = f"予期しないエラー: {e}"
        logger.error(error_msg)
        return error_msg, 500


# ローカルテスト用
if __name__ == "__main__":
    """
    ローカルテスト用：Cloud Functionコンテキストなしでメインハンドラーを実行
    """
    result = main_handler()
    print(f"結果: {result}")