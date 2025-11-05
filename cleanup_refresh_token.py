#!/usr/bin/env python3
"""
.envファイルからFITBIT_REFRESH_TOKENを削除するスクリプト
新しい認証フローではSecret Managerを使用するため、.envファイルから削除します。
"""

import os
import re
from pathlib import Path

def cleanup_refresh_token():
    """FITBIT_REFRESH_TOKENを.envファイルから削除"""
    env_file = Path(".env")
    
    if not env_file.exists():
        print("❌ .envファイルが見つかりません")
        return False
    
    # .envファイルを読み込み
    with open(env_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # FITBIT_REFRESH_TOKENの行を削除
    lines = content.split('\n')
    cleaned_lines = []
    removed_lines = []
    
    for line in lines:
        # FITBIT_REFRESH_TOKENの行をスキップ
        if line.strip().startswith('FITBIT_REFRESH_TOKEN='):
            removed_lines.append(line.strip())
            print(f"🗑️  削除: {line.strip()}")
            continue
        cleaned_lines.append(line)
    
    # ファイルに書き戻し
    cleaned_content = '\n'.join(cleaned_lines)
    with open(env_file, 'w', encoding='utf-8') as f:
        f.write(cleaned_content)
    
    if removed_lines:
        print("✅ FITBIT_REFRESH_TOKENを.envファイルから削除しました")
        print("💡 今後はSecret Managerでリフレッシュトークンが管理されます")
        print("🔒 セキュリティが向上しました")
    else:
        print("ℹ️  FITBIT_REFRESH_TOKENは既に.envファイルに存在しません")
    
    return True

def main():
    """メイン処理"""
    print("🧹 Fitbitリフレッシュトークンクリーンアップ")
    print("=" * 50)
    
    try:
        if cleanup_refresh_token():
            print("\n🎉 クリーンアップが完了しました！")
            print("💡 新しい認証フロー:")
            print("   1. FITBIT_AUTH_CODEで認証")
            print("   2. Secret Managerでトークン管理")
            print("   3. 自動的なトークン更新")
        else:
            print("\n❌ クリーンアップに失敗しました")
            return 1
    except Exception as e:
        print(f"❌ エラーが発生しました: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())
