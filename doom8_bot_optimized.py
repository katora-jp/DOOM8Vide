#!/usr/bin/env python3
"""
MINI DOOM PRO - AI Bot (Optimized Speed)
AI使用・高速化版。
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
DECISION_INTERVAL = 0.1  # 100ms（以前は200-300ms）
MAX_RETRIES = 10

# ========== 短縮プロンプト ==========
PROMPT = """FPSゲーム。操作を1つ:
forward/backward/left/right/turnLeft/turnRight/fire/jump

HP:{hp} 弾:{ammo} 敵:{enemies} 最寄:{dist:.1f}
操作: """

# ========== Ollama（高速設定） ==========
def ask_ollama(state):
    enemies = state['enemies']
    nearest_dist = 999
    if enemies:
        nearest = min(enemies, key=lambda e: 
            (e['x']-state['player']['x'])**2 + (e['y']-state['player']['y'])**2)
        nearest_dist = ((nearest['x']-state['player']['x'])**2 + 
                        (nearest['y']-state['player']['y'])**2)**0.5
    
    prompt = PROMPT.format(
        hp=f"{state['player']['hp']:.0f}",
        ammo=state['player']['ammo'],
        enemies=len(enemies),
        dist=nearest_dist
    )
    
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,  # 低め→高速・安定
                    "num_predict": 3,    # 生成トークン制限
                    "top_k": 5           # 候補削減
                }
            },
            timeout=15  # タイムアウト短縮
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
    
    # フォールバック：敵がいる場合は発射
    if enemies and state['player']['ammo'] > 0:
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
    print("MINI DOOM PRO - AI Bot (Optimized)")
    print(f"モデル: {OLLAMA_MODEL}")
    print(f"間隔: {DECISION_INTERVAL*1000:.0f}ms")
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
            
            action = ask_ollama(state)
            enemies = len(state['enemies'])
            print(f"[S{state['currentStageNum']}] HP:{state['player']['hp']:.0f} Enemy:{enemies} → {action}")
            send_command(page, action)
            time.sleep(DECISION_INTERVAL)
        
        browser.close()
        print("終了")

if __name__ == "__main__":
    main()
