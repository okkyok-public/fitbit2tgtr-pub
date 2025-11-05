#!/usr/bin/env python3
"""
PKCEパラメータ生成スクリプト（非対話版）
"""

import os
import base64
import secrets
import hashlib
from config import Config

def main():
    """PKCEパラメータを生成して表示"""
    print("🔐 PKCEパラメータ生成")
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
        print("🔐 Code Verifier:")
        print(f"FITBIT_CODE_VERIFIER={code_verifier}")
        print()
        print("📋 手順:")
        print("1. 上記URLをブラウザで開く")
        print("2. Fitbitアカウントでログイン")
        print("3. アプリケーションへのアクセスを許可")
        print("4. リダイレクト後のURLから'code'パラメータの値をコピー")
        print("5. 上記のFITBIT_CODE_VERIFIERを.envファイルに設定")
        print("6. 取得した認証コードをFITBIT_AUTH_CODEに設定")
        
        return 0
        
    except Exception as e:
        print(f"❌ エラーが発生しました: {e}")
        return 1

if __name__ == "__main__":
    import sys
    sys.exit(main())
