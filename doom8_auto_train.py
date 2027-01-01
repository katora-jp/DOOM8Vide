#!/usr/bin/env python3
"""
DOOM8 OVERDRIVE - Auto Training Bot
AIラボの学習ボタンを自動クリックして、継続的にAIを学習させる。
"""

import time
import sys
import os
from playwright.sync_api import sync_playwright

# ========== 設定 ==========
GAME_FILE = "DOOM8_OVERDRIVE.html"
TRAINING_DURATION = 25  # 学習にかかる時間（秒）
WAIT_BETWEEN = 5        # 学習間の間隔（秒）
MAX_SESSIONS = 0        # 0 = 無限ループ

# ========== 学習ボタンのセレクタ ==========
# 複数の可能なセレクタを試す
BUTTON_SELECTORS = [
    "text=200戦 集中学習",
    "text=80戦 学習",
    "button:has-text('学習')",
    "button:has-text('200戦')",
]

# ========== メイン ==========
def main():
    print("=" * 60)
    print("DOOM8 OVERDRIVE - Auto Training Bot")
    print("=" * 60)
    print(f"ゲーム: {GAME_FILE}")
    print(f"学習時間: {TRAINING_DURATION}秒")
    print(f"セッション間隔: {WAIT_BETWEEN}秒")
    print()
    
    game_path = os.path.abspath(GAME_FILE)
    if not os.path.exists(game_path):
        print(f"✗ ファイルが見つかりません: {game_path}")
        sys.exit(1)
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)  # 画面を表示
        page = browser.new_page()
        
        print(f"ゲームを読み込み中...")
        page.goto(f"file://{game_path}")
        time.sleep(3)
        
        print("✓ ゲーム読み込み完了")
        print()
        
        session = 0
        
        while True:
            session += 1
            if MAX_SESSIONS > 0 and session > MAX_SESSIONS:
                print(f"\n最大セッション数({MAX_SESSIONS})に到達")
                break
            
            print(f"--- セッション {session} ---")
            
            # ボタンをクリック（複数のセレクタを試す）
            clicked = False
            for selector in BUTTON_SELECTORS:
                try:
                    page.click(selector, timeout=2000)
                    print(f"  ✓ ボタンをクリック: {selector}")
                    clicked = True
                    break
                except:
                    continue
            
            if not clicked:
                print("  ⚠️ 学習ボタンが見つかりません")
                print("  手動でクリックしてください")
                # 手動クリックを待つ
                input("  Enterキーを押したら次へ... ")
            
            # 学習完了を待つ
            print(f"  学習中... ({TRAINING_DURATION}秒)")
            time.sleep(TRAINING_DURATION)
            
            print(f"  ✓ セッション {session} 完了")
            
            # 次のセッションまでの待機
            if WAIT_BETWEEN > 0:
                time.sleep(WAIT_BETWEEN)
        
        browser.close()
        print("\n学習bot終了")

if __name__ == "__main__":
    main()
