#!/usr/bin/env python3
"""
MINI DOOM PRO - AI Bot (Line of Sight)
壁越しの敵を無視。見えている敵のみをターゲットに発射。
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

# ========== 戦況判断（可視敵のみ） ==========
def get_visible_enemies(state):
    """視線が通っている敵のみを返す"""
    player = state['player']
    visible = []
    for e in state['enemies']:
        if e.get('visible', False):
            visible.append(e)
    return visible

def get_threat_direction(player, visible_enemies):
    """可視の敵が正面にいるかチェック"""
    if not visible_enemies:
        return False, 999
    
    nearest = min(visible_enemies, key=lambda e: 
        (e['x']-player['x'])**2 + (e['y']-player['y'])**2)
    
    dx = nearest['x'] - player['x']
    dy = nearest['y'] - player['y']
    dist = math.sqrt(dx*dx + dy*dy)
    
    enemy_angle = math.atan2(dy, dx)
    angle_diff = abs(enemy_angle - player['dir'])
    if angle_diff > math.pi:
        angle_diff = 2 * math.pi - angle_diff
    
    in_front = angle_diff < 0.785  # ±45度
    return in_front, dist

# ========== AIプロンプト ==========
def get_prompt(state, visible_enemies, in_front, nearest_dist):
    total_enemies = len(state['enemies'])
    visible_count = len(visible_enemies)
    
    if in_front and visible_enemies:
        return f"""FPSゲーム。見えている敵が正面にいます！
操作: fire / forward / backward / left / right / turnLeft / turnRight / jump

HP:{state['player']['hp']:.0f} 弾:{state['player']['ammo']} 見えている敵:{visible_count} 距離:{nearest_dist:.1f}
操作: """
    else:
        return f"""FPSゲーム。見えている敵が正面にいません。
操作: forward / backward / left / right / turnLeft / turnRight / jump
（fireは使えません）

HP:{state['player']['hp']:.0f} 弾:{state['player']['ammo']} 総敵:{total_enemies} 見えている敵:{visible_count}
操作: """

# ========== Ollama ==========
def ask_ollama(state, visible_enemies, in_front, nearest_dist):
    prompt = get_prompt(state, visible_enemies, in_front, nearest_dist)
    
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
            
            # 見えている敵が正面にいない場合はfireを除外
            if not in_front and "fire" in action:
                action = action.replace("fire", "").strip()
            
            for key, val in {
                "forward": "forward", "backward": "backward",
                "left": "left", "right": "right",
                "turnleft": "turnLeft", "turnright": "turnRight",
                "fire": "fire", "jump": "jump"
            }.items():
                if key in action:
                    if val == "fire" and not in_front:
                        continue
                    return val
    except:
        pass
    
    # フォールバック：見えている敵が正面にいる場合のみ発射
    if in_front and visible_enemies and state['player']['ammo'] > 0:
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
    print("MINI DOOM PRO - AI Bot (Line of Sight)")
    print(f"モデル: {OLLAMA_MODEL}")
    print("壁越しの敵は無視します")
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
            
            # 可視の敵のみを取得
            visible_enemies = get_visible_enemies(state)
            in_front, nearest_dist = get_threat_direction(state['player'], visible_enemies)
            
            action = ask_ollama(state, visible_enemies, in_front, nearest_dist)
            
            total = len(state['enemies'])
            visible = len(visible_enemies)
            front_status = "🔴 正面" if in_front else "⚪ 側面/後方/壁越し"
            print(f"[S{state['currentStageNum']}] HP:{state['player']['hp']:.0f} 敵:{visible}/{total} {front_status} → {action}")
            
            send_command(page, action)
            time.sleep(DECISION_INTERVAL)
        
        browser.close()
        print("終了")

if __name__ == "__main__":
    main()
