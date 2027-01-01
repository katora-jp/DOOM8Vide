#!/usr/bin/env python3
"""
DOOM8 OVERDRIVE - Auto Training Bot (Brave Edition)
システムのBraveブラウザを使用して自動学習。
"""

import time
import sys
import os
import shutil
from playwright.sync_api import sync_playwright

# ========== 設定 ==========
GAME_FILE = "DOOM8_OVERDRIVE.html"
COMPLETION_TIMEOUT = 120
BETWEEN_SESSIONS = 3
NOT_FOUND_WAIT = 10

# ========== Braveのパスを検出 ==========
def find_brave():
    """Braveブラウザのパスを検出"""
    possible_paths = [
        "/usr/bin/brave-browser",
        "/usr/bin/brave",
        "/usr/bin/brave-browser-stable",
        shutil.which("brave-browser"),
        shutil.which("brave"),
    ]
    
    for path in possible_paths:
        if path and os.path.exists(path):
            return path
    
    return None

# ========== メイン ==========
def main():
    print("=" * 60)
    print("DOOM8 OVERDRIVE - Auto Training Bot (Brave)")
    print("=" * 60)
    
    # Braveのパスを検出
    brave_path = find_brave()
    if not brave_path:
        print("✗ Braveブラウザが見つかりません")
        print("  インストールされているか確認してください")
        sys.exit(1)
    
    print(f"✓ Brave発見: {brave_path}")
    
    game_path = os.path.abspath(GAME_FILE)
    if not os.path.exists(game_path):
        print(f"✗ ファイルが見つかりません: {game_path}")
        sys.exit(1)
    
    with sync_playwright() as p:
        # Brave（Chromiumベース）を起動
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
                print(f"  ⚠️ ボタンが見つかりません。{NOT_FOUND_WAIT}秒後にスキップ...")
                time.sleep(NOT_FOUND_WAIT)
                try:
                    page.reload()
                    time.sleep(2)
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
