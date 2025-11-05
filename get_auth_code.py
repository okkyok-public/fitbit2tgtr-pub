#!/usr/bin/env python3
"""
Fitbit認証コード取得ヘルパー
このスクリプトは新しい認証コードを取得するためのURLを生成し、
取得したコードで自動的にトークンを更新します。
"""

import os
import sys
import webbrowser
import base64
import secrets
import hashlib
from config import Config
from fitbit_client import FitbitClient

def main():
    """認証コード取得のメイン処理"""
    print("🔐 Fitbit認証コード取得ヘルパー")
    print("=" * 50)
    
    try:
        # 設定を読み込み
        config = Config()
        client_id = config.fitbit_client_id
        
        if not client_id:
            print("❌ エラー: FITBIT_CLIENT_IDが設定されていません")
            return 1
        
        # PKCE用のパラメータを生成
        def generate_pkce_pair():
            code_verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode('utf-8').rstrip('=')
            code_challenge = base64.urlsafe_b64encode(
                hashlib.sha256(code_verifier.encode('utf-8')).digest()
            ).decode('utf-8').rstrip('=')
            return code_verifier, code_challenge
        
        code_verifier, code_challenge = generate_pkce_pair()
        
        # 認証URLを生成
        auth_url = (
            f"https://www.fitbit.com/oauth2/authorize?"
            f"response_type=code&"
            f"client_id={client_id}&"
            f"scope=activity+heartrate+profile+sleep+weight&"
            f"redirect_uri=http%3A%2F%2Flocalhost%3A8080%2F&"
            f"code_challenge={code_challenge}&"
            f"code_challenge_method=S256"
        )
        
        print(f"📱 Client ID: {client_id}")
        print(f"🔗 認証URL: {auth_url}")
        print()
        print("📋 手順:")
        print("1. 上記URLをブラウザで開く")
        print("2. Fitbitアカウントでログイン")
        print("3. アプリケーションへのアクセスを許可")
        print("4. リダイレクト後のURLから'code'パラメータの値をコピー")
        print()
        
        # ブラウザで開くかどうか確認
        try:
            open_browser = input("🌐 ブラウザで自動的に開きますか？ (y/N): ").strip().lower()
            if open_browser in ['y', 'yes']:
                print("🌐 ブラウザを開いています...")
                webbrowser.open(auth_url)
        except KeyboardInterrupt:
            print("\n👋 キャンセルされました")
            return 0
        
        # 認証コードを入力
        print()
        auth_code = input("📝 認証コードを入力してください: ").strip()
        
        if not auth_code:
            print("❌ 認証コードが入力されていません")
            return 1
        
        print("🔄 認証コードでトークンを更新中...")
        
        # 環境変数に一時的に設定
        os.environ['FITBIT_AUTH_CODE'] = auth_code
        os.environ['FITBIT_CODE_VERIFIER'] = code_verifier
        
        # Fitbitクライアントで自動復旧を実行
        fitbit_client = FitbitClient(config)
        
        print("✅ トークンの更新が完了しました！")
        print("⚠️  重要: FITBIT_AUTH_CODE環境変数を削除して再デプロイしてください")
        print(f"💡 FITBIT_CODE_VERIFIER={code_verifier}")
        
        return 0
        
    except KeyboardInterrupt:
        print("\n👋 キャンセルされました")
        return 0
    except Exception as e:
        print(f"❌ エラーが発生しました: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())

