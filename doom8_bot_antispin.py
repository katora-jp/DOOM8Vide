#!/usr/bin/env python3
"""
MINI DOOM PRO - AI Bot (Anti-Spin)
ぐるぐる回転を防ぐ。交互回転 + 前進しながら探索。
"""

import time
import sys
import os
import math
from playwright.sync_api import sync_playwright

# ========== 設定 ==========
GAME_FILE = "DOOM8.html"
DECISION_INTERVAL = 0.1
MAX_RETRIES = 10

# ========== 探索状態 ==========
turn_direction = 1  # 1=右, -1=左
turn_counter = 0
MOVE_COUNTER = 0

# ========== 戦況分析 ==========
def analyze(state):
    player = state['player']
    all_enemies = state['enemies']
    visible = [e for e in all_enemies if e.get('visible', False)]
    
    s = {
        'hp': player['hp'],
        'ammo': player['ammo'],
        'total': len(all_enemies),
        'visible': len(visible),
        'nearest_dist': 999,
        'visible_in_front': False,
        'visible_dist': 999,
    }
    
    if all_enemies:
        nearest = min(all_enemies, key=lambda e: 
            (e['x']-player['x'])**2 + (e['y']-player['y'])**2)
        s['nearest_dist'] = math.sqrt(
            (nearest['x']-player['x'])**2 + (nearest['y']-player['y'])**2)
    
    if visible:
        nv = min(visible, key=lambda e: 
            (e['x']-player['x'])**2 + (e['y']-player['y'])**2)
        dx = nv['x'] - player['x']
        dy = nv['y'] - player['y']
        s['visible_dist'] = math.sqrt(dx*dx + dy*dy)
        angle = math.atan2(dy, dx)
        diff = abs(angle - player['dir'])
        if diff > math.pi:
            diff = 2 * math.pi - diff
        s['visible_in_front'] = diff < 0.785
    
    return s

# ========== 行動決定（反ぐるぐる版） ==========
def decide(s):
    global turn_direction, turn_counter, MOVE_COUNTER
    
    # 敵が非常に近い → 発射
    if s['nearest_dist'] < 2 and s['ammo'] > 0:
        turn_counter = 0  # リセット
        return "fire", f"近接({s['nearest_dist']:.1f})→発射"
    
    # 正面に見えている敵 → 発射
    if s['visible_in_front'] and s['ammo'] > 0:
        turn_counter = 0
        return "fire", "正面→発射"
    
    # HPが低い & 敵が遠い → 後退
    if s['hp'] < 30 and s['nearest_dist'] > 5:
        turn_counter = 0
        return "backward", "HP低い→後退"
    
    # 敵がいるが見えない → 探索（ぐるぐる防止）
    if s['total'] > 0 and s['visible'] == 0:
        turn_counter += 1
        
        # 10回以上同じ方向に回ったら方向転換
        if turn_counter > 10:
            turn_direction *= -1
            turn_counter = 0
        
        # 5回転したら前進
        if turn_counter > 5:
            MOVE_COUNTER += 1
            if MOVE_COUNTER % 3 == 0:
                turn_counter = 0  # リセットして前進
                return "forward", "探索→前進"
        
        # 回転
        if turn_direction == 1:
            return "turnRight", f"探索→右回転({turn_counter})"
        else:
            return "turnLeft", f"探索→左回転({turn_counter})"
    
    # 見えている敵が側面 → 向き直す
    if s['visible'] > 0 and not s['visible_in_front']:
        turn_counter = 0
        return "turnRight", "敵に向く→右回転"
    
    # 敵がいない → 前進
    if s['total'] == 0:
        turn_counter = 0
        MOVE_COUNTER = 0
        return "forward", "敵なし→前進"
    
    turn_counter = 0
    return "forward", "デフォルト"

# ========== ゲーム制御 ==========
def get_state(page):
    try:
        return page.evaluate("() => window.DOOM8_API.getState()")
    except:
        return None

def send_command(page, action):
    try:
        page.evaluate("(a) => window.DOOM8_API.command(a, 80)", action)
    except:
        pass

def start_stage(page, num):
    try:
        page.evaluate("(n) => window.DOOM8_API.startStage(n, 'EASY')", num)
        time.sleep(0.8)
    except:
        pass

# ========== メイン ==========
def main():
    print("MINI DOOM PRO - AI Bot (Anti-Spin)")
    print("ぐるぐる回転防止版")
    print()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        
        game_path = os.path.abspath(GAME_FILE)
        page.goto(f"file://{game_path}")
        time.sleep(1.5)
        
        try:
            page.wait_for_function("() => window.DOOM8_API !== undefined", timeout=5000)
            print("✓ API OK")
        except:
            print("✗ API見つかりません")
            browser.close()
            sys.exit(1)
        
        current_stage = 1
        retries = 0
        
        print(f"\nステージ {current_stage} 開始...")
        start_stage(page, current_stage)
        
        while True:
            state = get_state(page)
            if not state:
                continue
            
            if state['mode'] == 'gameover':
                retries += 1
                print(f"💀 Stage {state['currentStageNum']} OVER ({retries}/{MAX_RETRIES})")
                if retries >= MAX_RETRIES:
                    current_stage += 1
                    retries = 0
                    if current_stage > 500:
                        print("🏆 完了!")
                        break
                    print(f"→ Stage {current_stage}")
                start_stage(page, current_stage)
                continue
            
            if state['mode'] == 'clear':
                print(f"✅ Stage {state['currentStageNum']} CLEAR!")
                current_stage = state['currentStageNum'] + 1
                retries = 0
                turn_counter = 0
                MOVE_COUNTER = 0
                if current_stage > 500:
                    print("🏆 全クリア!")
                    break
                print(f"→ Stage {current_stage}")
                start_stage(page, current_stage)
                continue
            
            if state['mode'] != 'playing':
                continue
            
            s = analyze(state)
            action, reason = decide(s)
            
            print(f"[S{state['currentStageNum']}] HP:{s['hp']:.0f} 敵:{s['visible']}/{s['total']} 最寄:{s['nearest_dist']:.1f} → {action} ({reason})")
            
            send_command(page, action)
            time.sleep(DECISION_INTERVAL)
        
        browser.close()
        print("終了")

if __name__ == "__main__":
    main()
