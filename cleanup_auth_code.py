#!/usr/bin/env python3
"""
認証コード使用後のクリーンアップスクリプト
FITBIT_AUTH_CODEを.envファイルから削除して、セキュリティを向上させます。
"""

import os
import re
from pathlib import Path

def cleanup_auth_code():
    """FITBIT_AUTH_CODEを.envファイルから削除"""
    env_file = Path(".env")
    
    if not env_file.exists():
        print("❌ .envファイルが見つかりません")
        return False
    
    # .envファイルを読み込み
    with open(env_file, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # FITBIT_AUTH_CODEの行を削除
    lines = content.split('\n')
    cleaned_lines = []
    
    for line in lines:
        # FITBIT_AUTH_CODEの行をスキップ
        if line.strip().startswith('FITBIT_AUTH_CODE='):
            print(f"🗑️  削除: {line.strip()}")
            continue
        cleaned_lines.append(line)
    
    # ファイルに書き戻し
    cleaned_content = '\n'.join(cleaned_lines)
    with open(env_file, 'w', encoding='utf-8') as f:
        f.write(cleaned_content)
    
    print("✅ FITBIT_AUTH_CODEを.envファイルから削除しました")
    print("💡 セキュリティが向上しました")
    return True

def main():
    """メイン処理"""
    print("🧹 Fitbit認証コードクリーンアップ")
    print("=" * 40)
    
    try:
        if cleanup_auth_code():
            print("\n🎉 クリーンアップが完了しました！")
            print("💡 今後は自動的にリフレッシュトークンが使用されます")
        else:
            print("\n❌ クリーンアップに失敗しました")
            return 1
    except Exception as e:
        print(f"❌ エラーが発生しました: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())
