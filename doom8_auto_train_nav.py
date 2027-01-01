#!/usr/bin/env python3
"""
DOOM8 OVERDRIVE - Auto Training Bot (AI Lab Navigation)
ページリロード後、AIラボタブを自動でクリックしてから学習。
"""

import time
import sys
import os
from playwright.sync_api import sync_playwright

# ========== 設定 ==========
GAME_FILE = "DOOM8_OVERDRIVE.html"
COMPLETION_TIMEOUT = 120
BETWEEN_SESSIONS = 3
NOT_FOUND_WAIT = 10

# ========== メイン ==========
def main():
    print("=" * 60)
    print("DOOM8 OVERDRIVE - Auto Training Bot (AI Lab Nav)")
    print("=" * 60)
    
    game_path = os.path.abspath(GAME_FILE)
    if not os.path.exists(game_path):
        print(f"✗ ファイルが見つかりません: {game_path}")
        sys.exit(1)
    
    with sync_playwright() as p:
        # Braveを起動
        brave_path = "/usr/bin/brave-browser"
        if not os.path.exists(brave_path):
            brave_path = "/usr/bin/brave"
        
        browser = p.chromium.launch(
            executable_path=brave_path,
            headless=False,
            args=["--no-sandbox"]
        )
        context = browser.new_context()
        page = context.new_page()
        
        print("ゲームを読み込み中...")
        page.goto(f"file://{game_path}")
        time.sleep(3)
        
        # AIラボタブを clicks
        print("AIラボタブに移動...")
        try:
            page.click("text=AIラボ", timeout=5000)
            time.sleep(1)
            print("✓ AIラボタブに移動")
        except:
            print("⚠️ AIラボタブが見つかりません")
        
        print()
        
        session = 0
        
        while True:
            session += 1
            print(f"--- セッション {session} ---")
            
            # AIラボタブがアクティブか確認、必要ならクリック
            try:
                ai_lab_tab = page.locator("text=AIラボ")
                if ai_lab_tab.count() > 0:
                    # タブが存在するか確認
                    pass
            except:
                pass
            
            # 学習ボタンをクリック
            selectors = [
                "text=500戦 徹底育成",
                "text=200戦 集中学習",
                "text=80戦 学習",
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
                # AIラボタブに戻ってみる
                print("  ⚠️ ボタンが見つかりません。AIラボタブを再クリック...")
                try:
                    page.click("text=AIラボ", timeout=2000)
                    time.sleep(1)
                except:
                    pass
                
                print(f"  {NOT_FOUND_WAIT}秒後にスキップ...")
                time.sleep(NOT_FOUND_WAIT)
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
