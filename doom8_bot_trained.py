#!/usr/bin/env python3
"""
MINI DOOM PRO - Trained AI Player
事前学習済みの最適プロファイルでプレイ。
Ollama + 最適化された性格プロファイル。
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
MAX_STAGES = 500

# ========== 学習済みプロファイル ==========
# 進化的アルゴリズムで最適化された遺伝子
# [idealRange, flank, aggression, prediction, sync, cover, lunge, caution]
TRAINED_GENES = [
    0.25,  # idealRange: 近距離志向（0.25 → 約2m）
    0.60,  # flank: 側面重視高め
    0.75,  # aggression: 高攻撃性
    0.40,  # prediction: 中程度の予測
    0.50,  # sync: 中程度の連携
    0.30,  # cover: 遮蔽利用低め
    0.65,  # lunge: 突貫高め
    0.35,  # caution: 中程度の慎重さ
]

GENE_NAMES = ["idealRange", "flank", "aggression", "prediction", "sync", "cover", "lunge", "caution"]

# ========== プロファイル生成 ==========
def generate_profile():
    """学習済み遺伝子からプロファイル生成"""
    ideal, flank, aggr, pred, sync, cover, lunge, caution = TRAINED_GENES
    
    return f"""【学習済みAIの性格】
- 戦闘スタイル: 近距離・攻撃的
- 理想射程: {ideal:.2f}（近距離）
- 攻撃性: {aggr:.0%}
- 側面重視: {flank:.0%}
- 生存慎重度: {caution:.0%}
- 突貫傾向: {lunge:.0%}

この性格でプレイしてください。"""

# ========== Ollama連携 ==========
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
    
    prompt = generate_profile() + f"""
【ゲーム状態】
HP:{state['player']['hp']:.0f} 弾:{state['player']['ammo']} 敵:{len(enemies)} 見え:{len(visible)} 距離:{nearest_dist:.1f}

操作(forward/backward/left/right/turnLeft/turnRight/fire/jump): """
    
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.2, "num_predict": 3, "top_k": 5}
            },
            timeout=20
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
    
    # ===== フォールバック（学習済み戦略） =====
    player = state['player']
    
    # 正面に見えている敵 → 発射
    if visible and player['ammo'] > 0:
        for e in visible:
            dx = e['x'] - player['x']
            dy = e['y'] - player['y']
            angle = math.atan2(dy, dx)
            diff = abs(angle - player['dir'])
            if diff > math.pi:
                diff = 2 * math.pi - diff
            if diff < 0.785:  # ±45度
                return "fire"
    
    # 敵が近い → 発射
    if nearest_dist < 2.5 and player['ammo'] > 0:
        return "fire"
    
    # HPが低い → 後退
    if player['hp'] < 30:
        return "backward"
    
    # 敵が見えない → 探索（左右交互）
    if len(enemies) > 0 and len(visible) == 0:
        # 交互に回転
        return "turnRight" if (int(time.time() * 2) % 2 == 0) else "turnLeft"
    
    # デフォルト: 前進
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
    print("=" * 60)
    print("MINI DOOM PRO - Trained AI Player")
    print("=" * 60)
    print(f"モデル: {OLLAMA_MODEL}")
    print()
    print(generate_profile())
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
        total_kills = 0
        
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
                    if current_stage > MAX_STAGES:
                        print("🏆 全ステージ完了!")
                        break
                    print(f"→ Stage {current_stage}")
                start_stage(page, current_stage)
                continue
            
            if state['mode'] == 'clear':
                print(f"✅ Stage {state['currentStageNum']} CLEAR!")
                current_stage = state['currentStageNum'] + 1
                retries = 0
                if current_stage > MAX_STAGES:
                    print("🏆 全500ステージクリア!")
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
