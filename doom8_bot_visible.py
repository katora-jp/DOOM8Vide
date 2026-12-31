#!/usr/bin/env python3
"""
MINI DOOM PRO - AI Bot (Simple Controls)
最低限の操作だけをAIに伝えるシンプル版。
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
DECISION_INTERVAL = 0.3
MAX_RETRIES = 10

# ========== AIに伝える操作一覧 ==========
CONTROLS_PROMPT = """あなたはFPSゲームの操作AIです。以下の操作から1つ選んで実行してください。

【利用可能な操作】
- forward : 前に進む
- backward : 後ろに下がる
- left : 左に横移動
- right : 右に横移動
- turnLeft : 左を向く
- turnRight : 右を向く
- fire : 撃つ
- jump : ジャンプ

【ゲーム状態】
"""

# ========== Ollama連携 ==========
def ask_ollama(state):
    """ゲーム状態をOllamaに送り、次のアクションを取得"""
    prompt = CONTROLS_PROMPT
    prompt += f"HP: {state['player']['hp']:.0f}\n"
    prompt += f"弾薬: {state['player']['ammo']}\n"
    prompt += f"敵の数: {len(state['enemies'])}\n"
    
    if state['enemies']:
        nearest = min(state['enemies'], key=lambda e: 
            (e['x']-state['player']['x'])**2 + (e['y']-state['player']['y'])**2)
        dist = ((nearest['x']-state['player']['x'])**2 + (nearest['y']-state['player']['y'])**2)**0.5
        prompt += f"最寄りの敵までの距離: {dist:.1f}\n"
    
    prompt += "\n操作 (forward/backward/left/right/turnLeft/turnRight/fire/jump のいずれか): "
    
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
            result = response.json()
            action = result.get("response", "").strip().lower()
            # アクション名をマッチ
            action_map = {
                "forward": "forward", "backward": "backward",
                "left": "left", "right": "right",
                "turnleft": "turnLeft", "turnright": "turnRight",
                "fire": "fire", "jump": "jump"
            }
            for key, value in action_map.items():
                if key in action:
                    return value
    except Exception as e:
        print(f"  ⚠️ AIエラー: {type(e).__name__}")
    
    return "forward"  # デフォルト

# ========== ゲーム制御 ==========
def get_state(page):
    try:
        return page.evaluate("() => window.DOOM8_API.getState()")
    except:
        return None

def send_command(page, action):
    try:
        page.evaluate("(a) => window.DOOM8_API.command(a, 100)", action)
    except:
        pass

def start_stage(page, num):
    try:
        page.evaluate("(n) => window.DOOM8_API.startStage(n, 'EASY')", num)
        time.sleep(1.5)
    except:
        pass

# ========== メイン ==========
def main():
    print("MINI DOOM PRO - AI Bot (Simple)")
    print(f"モデル: {OLLAMA_MODEL}")
    print()

    # Ollama確認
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
            
            # ゲームオーバー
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
            
            # クリア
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
            
            # AIに判断を仰ぐ
            action = ask_ollama(state)
            print(f"[S{state['currentStageNum']}] HP:{state['player']['hp']:.0f} Enemy:{len(state['enemies'])} → {action}")
            send_command(page, action)
            time.sleep(DECISION_INTERVAL)
        
        browser.close()
        print("終了")

if __name__ == "__main__":
    main()
