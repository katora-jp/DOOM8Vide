#!/usr/bin/env python3
"""
MINI DOOM PRO - AI Bot with Kimi Personality Profile
Kimiの学習データを性格プロファイルに変換してOllamaに渡す。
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
GAME_FILE = "DOOM8.html"  # my version with API
DECISION_INTERVAL = 0.15
MAX_RETRIES = 10

# ========== Kimiの学習データ → 性格プロファイル ==========
# genes: [idealRange, flank, aggression, prediction, sync, cover, lunge, caution]
KIMI_GENES = [0.495, 0.224, 0.564, 0.196, 0.424, 0.210, 0.569, 0.063]

GENE_NAMES = ["idealRange", "flank", "aggression", "prediction", "sync", "cover", "lunge", "caution"]

# 学習統計
SIM_WINS = 2
SIM_LOSSES = 78

# ========== 性格プロファイル生成 ==========
def generate_personality_profile():
    """遺伝子データから性格プロファイルを生成"""
    ideal_range, flank, aggression, prediction, sync, cover, lunge, caution = KIMI_GENES
    
    # 各遺伝子の解釈
    range_desc = "近距離" if ideal_range < 2 else "中距離" if ideal_range < 3 else "遠距離"
    aggression_desc = "非常に攻撃的" if aggression > 0.7 else "攻撃的" if aggression > 0.5 else "慎重"
    caution_desc = "非常に攻撃的（ caution低）" if caution < 0.2 else "慎重" if caution > 0.6 else "バランス"
    
    profile = f"""【Kimi学習済みAIの性格プロファイル】
- 理想射程: {range_desc}（{ideal_range:.2f}m）
- 攻撃性: {aggression_desc}（{aggression:.0%}）
- 側面重視: {flank:.0%}
- 弾道予測: {prediction:.0%}
- 連携同期: {sync:.0%}
- 遮蔽利用: {cover:.0%}
- 突貫傾向: {lunge:.0%}
- 生存慎重度: {caution:.0%}（{caution_desc}）

【学習統計】
- シミュレーション: {SIM_WINS}勝 {SIM_LOSSES}敗

この性格に従って行動してください。
"""
    return profile

# ========== Ollama連携 ==========
def ask_ollama(state, profile):
    """性格プロファイル + ゲーム状態をOllamaに渡す"""
    enemies = state['enemies']
    visible = [e for e in enemies if e.get('visible', False)]
    
    nearest_dist = 999
    if enemies:
        nearest = min(enemies, key=lambda e: 
            (e['x']-state['player']['x'])**2 + (e['y']-state['player']['y'])**2)
        nearest_dist = math.sqrt(
            (nearest['x']-state['player']['x'])**2 + 
            (nearest['y']-state['player']['y'])**2)
    
    prompt = profile + f"""
【現在のゲーム状態】
- HP: {state['player']['hp']:.0f}
- 弾薬: {state['player']['ammo']}
- 総敵: {len(enemies)}体
- 見えている敵: {len(visible)}体
- 最寄りの敵との距離: {nearest_dist:.1f}

【利用可能な操作】
- forward: 前進
- backward: 後退
- left: 左移動
- right: 右移動
- turnLeft: 左回転
- turnRight: 右回転
- fire: 発射
- jump: ジャンプ

この性格プロファイルに従って、次の操作を1つ選んでください。
操作: """
    
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3,
                    "num_predict": 5
                }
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
    except Exception as e:
        print(f"  ⚠️ Ollamaエラー: {type(e).__name__}")
    
    # フォールバック
    if visible and state['player']['ammo'] > 0:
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
    print("MINI DOOM PRO - AI Bot (Kimi Personality)")
    print(f"モデル: {OLLAMA_MODEL}")
    print()
    
    # 性格プロファイルを表示
    profile = generate_personality_profile()
    print(profile)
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
            
            action = ask_ollama(state, profile)
            enemies = len(state['enemies'])
            visible = len([e for e in state['enemies'] if e.get('visible', False)])
            print(f"[S{state['currentStageNum']}] HP:{state['player']['hp']:.0f} 敵:{visible}/{enemies} → {action}")
            
            send_command(page, action)
            time.sleep(DECISION_INTERVAL)
        
        browser.close()
        print("終了")

if __name__ == "__main__":
    main()
