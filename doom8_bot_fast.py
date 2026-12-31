#!/usr/bin/env python3
"""
MINI DOOM PRO - Ultra Fast Bot
AIなし・ルールベース・超高速版。
Ollama不要。純粋なロジックで動作。
"""

import time
import sys
import os
from playwright.sync_api import sync_playwright

# ========== 設定（超高速） ==========
GAME_FILE = "DOOM8.html"
DECISION_INTERVAL = 0.01  # 10ms（以前は200-500ms）
FIRE_INTERVAL = 0.22      # ゲームの発射クールダウンに合わせる
MAX_RETRIES = 5

# ========== ルールベースAI ==========
def decide_action(state):
    """ルールベースでアクションを決定（AI不要・ instant）"""
    player = state['player']
    enemies = state['enemies']
    
    if not enemies:
        # 敵がいない → アイテム取りに行く or ランダム移動
        return "forward"
    
    # 最寄りの敵を見つける
    nearest = min(enemies, key=lambda e: 
        (e['x']-player['x'])**2 + (e['y']-player['y'])**2)
    dist = ((nearest['x']-player['x'])**2 + (nearest['y']-player['y'])**2)**0.5
    
    # 戦略:
    # - 距離が近い → 発射
    # - HPが低い → 後退
    # - それ以外 → 前進
    
    if player['hp'] < 30:
        return "backward"  # Escape
    elif dist < 5:
        return "fire"  # Attack
    elif player['ammo'] == 0:
        return "forward"  # Find ammo
    else:
        return "forward"  # Approach

# ========== ゲーム制御（超高速） ==========
def get_state(page):
    try:
        return page.evaluate("() => window.DOOM8_API.getState()")
    except:
        return None

def send_command(page, action):
    try:
        if action == "fire":
            # 発射は1回のみ（クールダウンあり）
            page.evaluate("() => window.DOOM8_API.command('fire', 30)")
        else:
            page.evaluate("(a) => window.DOOM8_API.command(a, 50)", action)
    except:
        pass

def start_stage(page, num):
    try:
        page.evaluate("(n) => window.DOOM8_API.startStage(n, 'EASY')", num)
        time.sleep(0.5)  # 短縮
    except:
        pass

# ========== メイン（超高速ループ） ==========
def main():
    print("MINI DOOM PRO - Ultra Fast Bot")
    print("AIなし・ルールベース")
    print(f"間隔: {DECISION_INTERVAL*1000:.0f}ms")
    print()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)  # ヘッドレスで高速化
        page = browser.new_page()
        
        game_path = os.path.abspath(GAME_FILE)
        page.goto(f"file://{game_path}")
        time.sleep(1)
        
        try:
            page.wait_for_function("() => window.DOOM8_API !== undefined", timeout=5000)
            print("✓ API OK")
        except:
            print("✗ API見つかりません")
            browser.close()
            sys.exit(1)
        
        current_stage = 1
        retries = 0
        total_kills = 0
        start_time = time.time()
        
        print(f"\nステージ {current_stage} 開始...")
        start_stage(page, current_stage)
        
        loop_count = 0
        while True:
            loop_count += 1
            state = get_state(page)
            if not state:
                continue
            
            if state['mode'] == 'gameover':
                retries += 1
                if retries >= MAX_RETRIES:
                    current_stage += 1
                    retries = 0
                    if current_stage > 500:
                        elapsed = time.time() - start_time
                        print(f"\n🏆 完了! ({elapsed:.1f}秒, {loop_count}ループ)")
                        break
                    print(f"→ Stage {current_stage}")
                start_stage(page, current_stage)
                continue
            
            if state['mode'] == 'clear':
                elapsed = time.time() - start_time
                print(f"✅ Stage {state['currentStageNum']} CLEAR! ({elapsed:.1f}秒)")
                current_stage = state['currentStageNum'] + 1
                retries = 0
                if current_stage > 500:
                    print("🏆 全クリア!")
                    break
                start_stage(page, current_stage)
                continue
            
            if state['mode'] != 'playing':
                continue
            
            # ルールベースで決定（instant）
            action = decide_action(state)
            send_command(page, action)
            
            # 超短いスリープ
            time.sleep(DECISION_INTERVAL)
            
            # プログレス表示（100ループごと）
            if loop_count % 100 == 0:
                elapsed = time.time() - start_time
                print(f"[Stage {state['currentStageNum']}] HP:{state['player']['hp']:.0f} Enemy:{len(state['enemies'])} Loop:{loop_count} ({elapsed:.1f}s)")
        
        browser.close()
        print("終了")

if __name__ == "__main__":
    main()
