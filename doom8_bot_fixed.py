#!/usr/bin/env python3
"""
MINI DOOM PRO - AI Bot (Fixed)
ゲームオーバー時は同じステージをリトライするように修正。
"""

import json
import time
import sys
import requests
from playwright.sync_api import sync_playwright

# ========== 設定 ==========
OLLAMA_URL = "http://localhost:11434"
OLLAMA_MODEL = "qwen3.5:2b"  # 軽いモデル
GAME_FILE = "DOOM8.html"
DECISION_INTERVAL = 0.5
MAX_STAGES = 500
MAX_RETRIES = 10  # 同じステージの最大リトライ回数

# ========== Ollama連携 ==========
def ask_ollama(game_state):
    """ゲーム状態をOllamaに送り、次のアクションを取得"""
    prompt = f"""あなたはFPSゲームをプレイするAIです。次のアクションを1つ選んでください。

【状態】
- HP: {game_state['player']['hp']:.0f}
- 弾薬: {game_state['player']['ammo']}
- 敵: {len(game_state['enemies'])}体
- 自分の位置: ({game_state['player']['x']:.1f}, {game_state['player']['y']:.1f})

【敵の位置】
"""
    for i, enemy in enumerate(game_state['enemies'][:3]):
        dist = ((enemy['x'] - game_state['player']['x']) ** 2 + (enemy['y'] - game_state['player']['y']) ** 2) ** 0.5
        prompt += f"  敵{i+1}: 距離{dist:.1f}, HP{enemy['hp']:.0f}\n"

    prompt += """
【アクション】（一つだけ回答）
forward, backward, left, right, turnLeft, turnRight, fire, jump

アクション: """

    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.3, "num_predict": 10}
            },
            timeout=60  # タイムアウトを延長
        )
        if response.status_code == 200:
            result = response.json()
            action = result.get("response", "").strip().lower()
            for act in ["forward", "backward", "left", "right", "turnleft", "turnright", "fire", "jump"]:
                if act in action:
                    # 大文字小文字を修正
                    return {"turnleft": "turnLeft", "turnright": "turnRight"}.get(act, act)
            return "forward"
    except requests.exceptions.RequestException as e:
        print(f"  ⚠️ Ollamaタイムアウト/エラー: {type(e).__name__}")
    return "forward"  # デフォルト

# ========== ゲーム制御 ==========
def get_game_state(page):
    try:
        return page.evaluate("() => window.DOOM8_API.getState()")
    except Exception as e:
        print(f"状態取得エラー: {e}")
        return None

def send_command(page, action):
    try:
        page.evaluate("(action) => window.DOOM8_API.command(action, 100)", action)
        return True
    except Exception as e:
        print(f"コマンド送信エラー: {e}")
        return False

def start_stage(page, stage_num=1, diff="EASY"):
    try:
        page.evaluate("([num, diff]) => window.DOOM8_API.startStage(num, diff)", [stage_num, diff])
        time.sleep(1.5)
        return True
    except Exception as e:
        print(f"ステージ開始エラー: {e}")
        return False

def is_stage_unlocked(page, stage_num):
    """ステージが解除されているか確認（簡易版）"""
    # ステージ1と10の倍数は常に解除
    if stage_num == 1 or stage_num % 10 == 0:
        return True
    # それ以外はゲーム側のロジックに任せる
    return True

# ========== メインループ ==========
def main():
    print("=" * 50)
    print("MINI DOOM PRO - AI Bot (Fixed)")
    print("=" * 50)
    print(f"Ollama: {OLLAMA_URL}")
    print(f"モデル: {OLLAMA_MODEL}")
    print(f"ゲーム: {GAME_FILE}")
    print(f"最大リトライ: {MAX_RETRIES}回/ステージ")
    print()

    # Ollama接続確認
    try:
        requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        print("✓ Ollama接続OK")
    except:
        print("✗ Ollamaに接続できません")
        sys.exit(1)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        import os
        game_path = os.path.abspath(GAME_FILE)
        page.goto(f"file://{game_path}")
        print(f"✓ ゲーム読み込み: {game_path}")
        time.sleep(2)

        try:
            page.wait_for_function("() => window.DOOM8_API !== undefined", timeout=5000)
            print("✓ DOOM8_API利用可能")
        except:
            print("✗ DOOM8_APIが見つかりません")
            browser.close()
            sys.exit(1)

        current_stage = 1
        retries = 0

        # ステージ1を開始
        print(f"\nステージ {current_stage} を開始...")
        start_stage(page, current_stage, "EASY")
        time.sleep(2)

        while True:
            state = get_game_state(page)
            if not state:
                time.sleep(1)
                continue

            # ゲームオーバー
            if state['mode'] == 'gameover':
                retries += 1
                print(f"\n💀 GAME OVER - Stage {state['currentStageNum']} (リトライ {retries}/{MAX_RETRIES})")

                if retries >= MAX_RETRIES:
                    print(f"⚠️ ステージ {current_stage} を {MAX_RETRIES}回リトライしてもクリアできません")
                    print("スキップして次のステージへ...")
                    current_stage += 1
                    retries = 0
                    if current_stage > MAX_STAGES:
                        print("🏆 全ステージ終了！")
                        break
                    start_stage(page, current_stage, "EASY")
                    time.sleep(2)
                else:
                    # 同じステージをリトライ
                    print(f"ステージ {current_stage} をリトライ...")
                    start_stage(page, current_stage, "EASY")
                    time.sleep(2)
                continue

            # ステージクリア
            if state['mode'] == 'clear':
                cleared_stage = state['currentStageNum']
                print(f"\n✅ STAGE {cleared_stage} CLEAR!")
                current_stage = cleared_stage + 1
                retries = 0

                if current_stage > MAX_STAGES:
                    print("🏆 全500ステージクリア！")
                    break

                print(f"次のステージ {current_stage} に進みます...")
                start_stage(page, current_stage, "EASY")
                time.sleep(2)
                continue

            if state['mode'] != 'playing':
                time.sleep(0.5)
                continue

            # AIに判断を仰ぐ
            action = ask_ollama(state)
            hp = state['player']['hp']
            ammo = state['player']['ammo']
            enemies = len(state['enemies'])
            print(f"[S{state['currentStageNum']}] HP:{hp:.0f} Ammo:{ammo} Enemy:{enemies} → {action}")

            send_command(page, action)
            time.sleep(DECISION_INTERVAL)

        browser.close()
        print("\nボット終了")

if __name__ == "__main__":
    main()
