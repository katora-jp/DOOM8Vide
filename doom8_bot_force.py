#!/usr/bin/env python3
"""
MINI DOOM PRO - AI Bot (Force Fire)
敵がいる場合は強制発射。AIは移動のみ担当。
"""

import time
import sys
import os
import requests
from playwright.sync_api import sync_playwright

# ========== 設定 ==========
OLLAMA_URL = "http://localhost:11434"
OLLAMA_MODEL = "qwen3.5:2b"
GAME_FILE = "DOOM8.html"
DECISION_INTERVAL = 0.2
MAX_RETRIES = 10

# ========== AIプロンプト（移動のみ） ==========
MOVE_PROMPT = """FPSゲームの移動AIです。移動操作を1つ選んでください。

移動操作:
- forward: 前進
- backward: 後退
- left: 左移動
- right: 右移動
- turnLeft: 左回転
- turnRight: 右回転

状態:
HP: {hp}
敵の数: {enemy_count}
最寄りの敵との距離: {nearest_dist:.1f}

移動操作: """

# ========== Ollama ==========
def ask_ollama_move(state):
    enemies = state['enemies']
    nearest_dist = 999
    if enemies:
        nearest = min(enemies, key=lambda e: 
            (e['x']-state['player']['x'])**2 + (e['y']-state['player']['y'])**2)
        nearest_dist = ((nearest['x']-state['player']['x'])**2 + 
                        (nearest['y']-state['player']['y'])**2)**0.5
    
    prompt = MOVE_PROMPT.format(
        hp=f"{state['player']['hp']:.0f}",
        enemy_count=len(enemies),
        nearest_dist=nearest_dist
    )
    
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.5, "num_predict": 5}
            },
            timeout=30
        )
        if response.status_code == 200:
            action = response.json().get("response", "").strip().lower()
            for key, val in {
                "forward": "forward", "backward": "backward",
                "left": "left", "right": "right",
                "turnleft": "turnLeft", "turnright": "turnRight"
            }.items():
                if key in action:
                    return val
    except:
        pass
    return "forward"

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

def force_fire(page, count=3):
    """強制発射"""
    for _ in range(count):
        try:
            page.evaluate("() => window.DOOM8_API.command('fire', 50)")
        except:
            pass
        time.sleep(0.25)  # 発射間隔

def start_stage(page, num):
    try:
        page.evaluate("(n) => window.DOOM8_API.startStage(n, 'EASY')", num)
        time.sleep(1.5)
    except:
        pass

# ========== メイン ==========
def main():
    print("MINI DOOM PRO - AI Bot (Force Fire)")
    print(f"モデル: {OLLAMA_MODEL}")
    print(" enemy がいる場合は自動発射")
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
        time.sleep(2)
        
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
        time.sleep(2)
        
        while True:
            state = get_state(page)
            if not state:
                time.sleep(0.5)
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
                else:
                    print(f"↻ Stage {current_stage} リトライ")
                start_stage(page, current_stage)
                time.sleep(1.5)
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
                time.sleep(1.5)
                continue
            
            if state['mode'] != 'playing':
                time.sleep(0.3)
                continue
            
            enemies = state['enemies']
            ammo = state['player']['ammo']
            
            # 敵がいて弾薬がある場合は強制発射
            if enemies and ammo > 0:
                print(f"[S{state['currentStageNum']}] 🔫 FIRING! Enemy:{len(enemies)} Ammo:{ammo}")
                force_fire(page, 3)
            else:
                # 移動のみAIに任せる
                action = ask_ollama_move(state)
                print(f"[S{state['currentStageNum']}] HP:{state['player']['hp']:.0f} Enemy:{len(enemies)} → {action}")
                send_command(page, action)
            
            time.sleep(DECISION_INTERVAL)
        
        browser.close()
        print("終了")

if __name__ == "__main__":
    main()
