#!/usr/bin/env python3
"""
DOOM8 OVERDRIVE - Auto Training Bot (Completion Detection)
学習完了を検知してから次のセッションへ進む。
"""

import time
import sys
import os
from playwright.sync_api import sync_playwright

# ========== 設定 ==========
GAME_FILE = "DOOM8_OVERDRIVE.html"
MAX_WAIT = 120  # 最大待機時間（秒）
CHECK_INTERVAL = 2  # 完了チェック間隔（秒）

# ========== 完了検知のセレクタ ==========
# 学習完了を示す要素
COMPLETION_SELECTORS = [
    "text=学習セッション完了",
    "text=完了",
    "text=学習完了",
]

# 学習中のインジケータ
TRAINING_SELECTORS = [
    "text=学習中",
    "text=学習セッション",
]

# ========== メイン ==========
def main():
    print("=" * 60)
    print("DOOM8 OVERDRIVE - Auto Training Bot (Smart Wait)")
    print("=" * 60)
    print(f"ゲーム: {GAME_FILE}")
    print(f"最大待機: {MAX_WAIT}秒")
    print()
    
    game_path = os.path.abspath(GAME_FILE)
    if not os.path.exists(game_path):
        print(f"✗ ファイルが見つかりません: {game_path}")
        sys.exit(1)
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        
        print("ゲームを読み込み中...")
        page.goto(f"file://{game_path}")
        time.sleep(3)
        print("✓ 読み込み完了")
        print()
        
        session = 0
        
        while True:
            session += 1
            print(f"--- セッション {session} ---")
            
            # 学習ボタンをクリック
            selectors = [
                "text=500戦 徹底育成",
                "text=200戦 集中学習",
                "text=80戦 学習",
                "button:has-text('学習')",
            ]
            
            clicked = False
            for selector in selectors:
                try:
                    page.click(selector, timeout=2000)
                    print(f"  ✓ クリック: {selector}")
                    clicked = True
                    break
                except:
                    continue
            
            if not clicked:
                print("  ⚠️ ボタンが見つかりません")
                input("  Enterキーで次へ... ")
            
            # 学習完了を待つ
            print("  学習完了を待機中...")
            start_time = time.time()
            completed = False
            
            while time.time() - start_time < MAX_WAIT:
                # 完了インジケータをチェック
                for selector in COMPLETION_SELECTORS:
                    try:
                        if page.is_visible(selector, timeout=500):
                            elapsed = time.time() - start_time
                            print(f"  ✓ 完了を検知 ({elapsed:.1f}秒)")
                            completed = True
                            break
                    except:
                        pass
                
                if completed:
                    break
                
                time.sleep(CHECK_INTERVAL)
            
            if not completed:
                elapsed = time.time() - start_time
                print(f"  ⚠️ タイムアウト ({elapsed:.1f}秒)")
            
            print(f"  ✓ セッション {session} 完了")
            print()
            
            # 短い間隔
            time.sleep(2)
        
        browser.close()
        print("\n終了")

if __name__ == "__main__":
    main()
