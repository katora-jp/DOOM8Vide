#!/usr/bin/env python3
"""
DOOM8 OVERDRIVE - Auto Training Bot (Auto-skip)
ボタンが見つからない時は10秒後に自動で次へ進む。
"""

import time
import sys
import os
from playwright.sync_api import sync_playwright

# ========== 設定 ==========
GAME_FILE = "DOOM8_OVERDRIVE.html"
COMPLETION_TIMEOUT = 120
BETWEEN_SESSIONS = 3
NOT_FOUND_WAIT = 10  # ボタンが見つからない時の待機時間

# ========== メイン ==========
def main():
    print("=" * 60)
    print("DOOM8 OVERDRIVE - Auto Training Bot (Auto-skip)")
    print("=" * 60)
    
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
        print("✓ 読み込み完了\n")
        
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
                print(f"  ⚠️ ボタンが見つかりません。{NOT_FOUND_WAIT}秒後に自動スキップ...")
                time.sleep(NOT_FOUND_WAIT)
                
                # ページをリロードして再試行
                try:
                    page.reload()
                    time.sleep(2)
                    print("  ✓ ページをリロードしました")
                except:
                    pass
                continue
            
            # 学習開始を待つ
            time.sleep(2)
            
            # 学習完了を待つ
            print("  学習完了を待機...")
            start_time = time.time()
            
            while time.time() - start_time < COMPLETION_TIMEOUT:
                try:
                    body_text = page.inner_text("body")
                    if "学習セッション完了" in body_text or "学習完了" in body_text:
                        elapsed = time.time() - start_time
                        if elapsed > 5:
                            print(f"  ✓ 完了を検知 ({elapsed:.1f}秒)")
                            break
                except:
                    pass
                time.sleep(2)
            else:
                elapsed = time.time() - start_time
                print(f"  ⚠️ タイムアウト ({elapsed:.1f}秒)")
            
            print(f"  ✓ セッション {session} 完了\n")
            time.sleep(BETWEEN_SESSIONS)
        
        browser.close()
        print("終了")

if __name__ == "__main__":
    main()
