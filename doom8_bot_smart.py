#!/usr/bin/env python3
"""
MINI DOOM PRO - AI Bot (Smart Search)
見えない敵が近くにいる時は探索行動。盲目的前進をやめる。
"""

import time
import sys
import os
import math
import requests
from playwright.sync_api import sync_playwright

# ========== 設定 ==========
OLLAMA_URL = "http://localhost:11434"
OLLAMA_MODEL = "qwen3.5:2b"
GAME_FILE = "DOOM8.html"
DECISION_INTERVAL = 0.1
MAX_RETRIES = 10

# ========== 戦況判断 ==========
def analyze_situation(state):
    """戦況を分析"""
    player = state['player']
    all_enemies = state['enemies']
    visible_enemies = [e for e in all_enemies if e.get('visible', False)]
    
    result = {
        'total_enemies': len(all_enemies),
        'visible_enemies': len(visible_enemies),
        'nearest_enemy_dist': 999,
        'visible_in_front': False,
        'visible_nearest_dist': 999,
        'hp': player['hp'],
        'ammo': player['ammo'],
    }
    
    # 最寄りの敵（可視/不可視問わず）
    if all_enemies:
        nearest = min(all_enemies, key=lambda e: 
            (e['x']-player['x'])**2 + (e['y']-player['y'])**2)
        result['nearest_enemy_dist'] = math.sqrt(
            (nearest['x']-player['x'])**2 + (nearest['y']-player['y'])**2)
    
    # 可視の敵が正面にいるか
    if visible_enemies:
        nearest_vis = min(visible_enemies, key=lambda e: 
            (e['x']-player['x'])**2 + (e['y']-player['y'])**2)
        dx = nearest_vis['x'] - player['x']
        dy = nearest_vis['y'] - player['y']
        dist = math.sqrt(dx*dx + dy*dy)
        result['visible_nearest_dist'] = dist
        
        enemy_angle = math.atan2(dy, dx)
        angle_diff = abs(enemy_angle - player['dir'])
        if angle_diff > math.pi:
            angle_diff = 2 * math.pi - angle_diff
        result['visible_in_front'] = angle_diff < 0.785
    
    return result

# ========== 行動決定（ルールベース + AI） ==========
def decide_action(state, situation):
    """状況に応じて行動を決定"""
    
    # 1. HPが低い → 後退
    if situation['hp'] < 30:
        return "backward", "HP低い→後退"
    
    # 2. 可視の敵が正面にいる → 発射
    if situation['visible_in_front'] and situation['ammo'] > 0:
        return "fire", "正面に敵→発射"
    
    # 3. 敵がいるが見えない → 探索（回転）
    if situation['total_enemies'] > 0 and situation['visible_enemies'] == 0:
        # 近くにいるが見えない → 回転して探す
        if situation['nearest_enemy_dist'] < 8:
            return "turnLeft", "敵探索→左回転"
        else:
            return "forward", "敵探索→前進"
    
    # 4. 可視の敵がいるが正面でない → 回転して向ける
    if situation['visible_enemies'] > 0 and not situation['visible_in_front']:
        return "turnRight", "敵に向く→右回転"
    
    # 5. 敵がいない → 前進
    if situation['total_enemies'] == 0:
        return "forward", "敵なし→前進"
    
    # デフォルト
    return "forward", "デフォルト"

# ========== Ollama（オプション：使わない場合はルールのみ） ==========
def ask_ollama(situation):
    """AIに判断を仰ぐ（フォールバック用）"""
    prompt = f"""FPSゲームの状況:
HP:{situation['hp']:.0f} 弾:{situation['ammo']}
総敵:{situation['total_enemies']} 見えている敵:{situation['visible_enemies']}
最寄りの敵までの距離:{situation['nearest_enemy_dist']:.1f}
正面に見えている敵: {'YES' if situation['visible_in_front'] else 'NO'}

操作 (forward/backward/left/right/turnLeft/turnRight/fire/jump): """
    
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.1, "num_predict": 3}
            },
            timeout=10
        )
        if response.status_code == 200:
            action = response.json().get("response", "").strip().lower()
            for key, val in {
                "forward": "forward", "backward": "backward",
                "left": "left", "right": "right",
                "turnleft": "turnLeft", "turnright": "turnRight",
                "fire": "fire", "jump": "jump"
            }.items():
                if key in action:
                    return val
    except:
        pass
    return None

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
    print("MINI DOOM PRO - AI Bot (Smart Search)")
    print(f"モデル: {OLLAMA_MODEL}")
    print("見えない敵が近くにいる時は探索します")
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
                if current_stage > 500:
                    print("🏆 全クリア!")
                    break
                print(f"→ Stage {current_stage}")
                start_stage(page, current_stage)
                continue
            
            if state['mode'] != 'playing':
                continue
            
            # 戦況分析
            situation = analyze_situation(state)
            
            # 行動決定（ルールベース優先）
            action, reason = decide_action(state, situation)
            
            print(f"[S{state['currentStageNum']}] HP:{situation['hp']:.0f} 敵:{situation['visible_enemies']}/{situation['total_enemies']} 最寄:{situation['nearest_enemy_dist']:.1f} → {action} ({reason})")
            
            send_command(page, action)
            time.sleep(DECISION_INTERVAL)
        
        browser.close()
        print("終了")

if __name__ == "__main__":
    main()
