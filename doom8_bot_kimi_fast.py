#!/usr/bin/env python3
"""
MINI DOOM PRO - AI Bot (Kimi Personality - Fast)
Kimiの性格プロファイル + Ollama（高速化版）。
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
DECISION_INTERVAL = 0.15
MAX_RETRIES = 10

# ========== 簡潔な性格プロファイル ==========
# Kimi genes: [idealRange, flank, aggression, prediction, sync, cover, lunge, caution]
# → 近距離・攻撃的・慎重さ低い
PERSONALITY = "近距離戦・攻撃的・慎重さ低い"

# ========== Ollama連携（高速版） ==========
def ask_ollama(state):
    enemies = state['enemies']
    visible = [e for e in enemies if e.get('visible', False)]
    
    nearest_dist = 999
    if enemies:
        nearest = min(enemies, key=lambda e: 
            (e['x']-state['player']['x'])**2 + (e['y']-state['player']['y'])**2)
        nearest_dist = math.sqrt(
            (nearest['x']-state['player']['x'])**2 + 
            (nearest['y']-state['player']['y'])**2)
    
    # 短いプロンプト
    prompt = f"""FPSゲーム。性格:{PERSONALITY}
HP:{state['player']['hp']:.0f} 弾:{state['player']['ammo']} 敵:{len(enemies)} 見え:{len(visible)} 距離:{nearest_dist:.1f}
操作(forward/backward/left/right/turnLeft/turnRight/fire/jump): """
    
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.2,
                    "num_predict": 3,
                    "top_k": 5
                }
            },
            timeout=30  # タイムアウト延長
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
    except requests.exceptions.ReadTimeout:
        print("  ⚠️ Ollamaタイムアウト（フォールバック）")
    except Exception as e:
        print(f"  ⚠️ Ollamaエラー: {type(e).__name__}")
    
    # ===== 改善されたフォールバック =====
    # 敵が見えている & 正面にいる → 発射
    if visible:
        player = state['player']
        for e in visible:
            dx = e['x'] - player['x']
            dy = e['y'] - player['y']
            angle = math.atan2(dy, dx)
            diff = abs(angle - player['dir'])
            if diff > math.pi:
                diff = 2 * math.pi - diff
            if diff < 0.785 and state['player']['ammo'] > 0:
                return "fire"
    
    # 敵が近い → 発射（見えていなくても）
    if nearest_dist < 2 and state['player']['ammo'] > 0:
        return "fire"
    
    # HPが低い → 後退
    if state['player']['hp'] < 30:
        return "backward"
    
    # 敵が見えない → 回転して探索
    if len(enemies) > 0 and len(visible) == 0:
        return "turnLeft"
    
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

def start_stage(page, num):
    try:
        page.evaluate("(n) => window.DOOM8_API.startStage(n, 'EASY')", num)
        time.sleep(0.8)
    except:
        pass

# ========== メイン ==========
def main():
    print("MINI DOOM PRO - AI Bot (Kimi Personality - Fast)")
    print(f"モデル: {OLLAMA_MODEL}")
    print(f"性格: {PERSONALITY}")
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
            visible = len([e for e in state['enemies'] if e.get('visible', False)])
            print(f"[S{state['currentStageNum']}] HP:{state['player']['hp']:.0f} 敵:{visible}/{enemies} → {action}")
            
            send_command(page, action)
            time.sleep(DECISION_INTERVAL)
        
        browser.close()
        print("終了")

if __name__ == "__main__":
    main()
