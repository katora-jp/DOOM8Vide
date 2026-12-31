#!/usr/bin/env python3
"""
MINI DOOM PRO - AI Bot (Correct Fire)
敵が正面にいる時だけ発射。それ以外は移動。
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
def get_threat_direction(player, enemies):
    """敵が正面にいるかチェック
    Returns: (has_enemy_in_front, nearest_dist, angle_to_nearest)
    """
    if not enemies:
        return False, 999, 0
    
    nearest = min(enemies, key=lambda e: 
        (e['x']-player['x'])**2 + (e['y']-player['y'])**2)
    
    dx = nearest['x'] - player['x']
    dy = nearest['y'] - player['y']
    dist = math.sqrt(dx*dx + dy*dy)
    
    # 敵までの角度
    enemy_angle = math.atan2(dy, dx)
    # プレイヤーの向きとの差
    angle_diff = abs(enemy_angle - player['dir'])
    # 2πを考慮
    if angle_diff > math.pi:
        angle_diff = 2 * math.pi - angle_diff
    
    # 正面（±45度 = ±0.785ラジアン）以内にいるか
    in_front = angle_diff < 0.785
    
    return in_front, dist, angle_diff

# ========== AIプロンプト ==========
def get_prompt(state, in_front, nearest_dist):
    enemies = state['enemies']
    
    if in_front and enemies:
        return f"""FPSゲーム。敵が正面にいます！
操作: fire / forward / backward / left / right / turnLeft / turnRight / jump

HP:{state['player']['hp']:.0f} 弾:{state['player']['ammo']} 敵:{len(enemies)} 距離:{nearest_dist:.1f}
操作: """
    else:
        return f"""FPSゲーム。敵は正面にいません。
操作: forward / backward / left / right / turnLeft / turnRight / jump
（fireは使えません）

HP:{state['player']['hp']:.0f} 弾:{state['player']['ammo']} 敵:{len(enemies)}
操作: """

# ========== Ollama ==========
def ask_ollama(state, in_front, nearest_dist):
    prompt = get_prompt(state, in_front, nearest_dist)
    
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,
                    "num_predict": 3,
                    "top_k": 5
                }
            },
            timeout=15
        )
        if response.status_code == 200:
            action = response.json().get("response", "").strip().lower()
            
            # 正面に敵がいない場合はfireを除外
            if not in_front and "fire" in action:
                action = action.replace("fire", "").strip()
            
            for key, val in {
                "forward": "forward", "backward": "backward",
                "left": "left", "right": "right",
                "turnleft": "turnLeft", "turnright": "turnRight",
                "fire": "fire", "jump": "jump"
            }.items():
                if key in action:
                    # 正面にいないのにfireが返ってきたら無視
                    if val == "fire" and not in_front:
                        continue
                    return val
    except:
        pass
    
    # フォールバック
    if in_front and state['enemies'] and state['player']['ammo'] > 0:
        return "fire"
    return "forward"

# ========== ゲーム制御 ==========
def get_state(page):
    try:
        return page.evaluate("() => window.DOOM8_API.getState()")
    except:
        return None

def send_command(page, action):
    try:
        page.evaluate("(a) => window.DOOM8_API.command(a, 50)", action)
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
    print("MINI DOOM PRO - AI Bot (Correct Fire)")
    print(f"モデル: {OLLAMA_MODEL}")
    print()

    try:
        requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        print("✓ Ollama OK")
    except:
        print("✗ Ollama接続失敗")
        sys.exit(1)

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
            
            # 正面に敵がいるかチェック
            in_front, nearest_dist, angle_diff = get_threat_direction(
                state['player'], state['enemies']
            )
            
            action = ask_ollama(state, in_front, nearest_dist)
            
            enemies = len(state['enemies'])
            front_status = "🔴 正面" if in_front else "⚪ 側面/後方"
            print(f"[S{state['currentStageNum']}] HP:{state['player']['hp']:.0f} Enemy:{enemies} {front_status} → {action}")
            
            send_command(page, action)
            time.sleep(DECISION_INTERVAL)
        
        browser.close()
        print("終了")

if __name__ == "__main__":
    main()
