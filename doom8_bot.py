#!/usr/bin/env python3
"""
MINI DOOM PRO - AI Bot
Ollama (local LLM) を使ってゲームを自動プレイするボット。

Usage:
    pip install playwright requests
    playwright install chromium
    ollama serve  # Ollamaが起動していること
    ollama pull qwen2.5:7b  # または任意のモデル
    python doom8_bot.py
"""

import json
import time
import sys
import requests
from playwright.sync_api import sync_playwright

# ========== 設定 ==========
OLLAMA_URL = "http://localhost:11434"
OLLAMA_MODEL = "qwen2.5:7b"  # 変更可能
GAME_FILE = "DOOM8.html"  #同じディレクトリのHTMLファイル
DECISION_INTERVAL = 0.5  # 秒（AIの判断間隔）
MAX_STAGES = 500

# ========== Ollama連携 ==========
def ask_ollama(game_state):
    """ゲーム状態をOllamaに送り、次のアクションを取得"""
    prompt = f"""あなたはFPSゲーム「MINI DOOM PRO」をプレイするAIです。
以下のゲーム状態を分析して、次のアクションを1つだけ選んでください。

【ゲーム状態】
- プレイヤー位置: ({game_state['player']['x']:.1f}, {game_state['player']['y']:.1f})
- プレイヤー向き: {game_state['player']['dir']:.2f} ラジアン
- HP: {game_state['player']['hp']}
- 弾薬: {game_state['player']['ammo']}
- 残り敵: {len(game_state['enemies'])}体
- ステージ: {game_state['currentStageNum']}

【敵の位置】
"""
    for i, enemy in enumerate(game_state['enemies'][:5]):  # 最大5体
        dist = ((enemy['x'] - game_state['player']['x']) ** 2 + (enemy['y'] - game_state['player']['y']) ** 2) ** 0.5
        prompt += f"  敵{i+1}: ({enemy['x']:.1f}, {enemy['y']:.1f}) 距離:{dist:.1f} HP:{enemy['hp']}\n"

    prompt += """
【選択肢】（この形式でだけ答えてください: アクション名）
- forward: 前進
- backward: 後退
- left: 左に横移動
- right: 右に横移動
- turnLeft: 左に回転
- turnRight: 右に回転
- fire: 発射
- jump: ジャンプ

次のアクション: """

    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.3}
            },
            timeout=30
        )
        if response.status_code == 200:
            result = response.json()
            action = result.get("response", "").strip().lower()
            # アクション名を抽出
            for act in ["forward", "backward", "left", "right", "turnLeft", "turnRight", "fire", "jump"]:
                if act.lower() in action:
                    return act
            return "forward"  # デフォルト
        else:
            print(f"Ollamaエラー: {response.status_code}")
            return "forward"
    except requests.exceptions.RequestException as e:
        print(f"Ollama接続エラー: {e}")
        return "forward"

# ========== ゲーム制御 ==========
def get_game_state(page):
    """ブラウザからゲーム状態を取得"""
    try:
        state = page.evaluate("() => window.DOOM8_API.getState()")
        return state
    except Exception as e:
        print(f"状態取得エラー: {e}")
        return None

def send_command(page, action):
    """アクションをゲームに送信"""
    try:
        page.evaluate(f"(action) => window.DOOM8_API.command(action, 100)", action)
        return True
    except Exception as e:
        print(f"コマンド送信エラー: {e}")
        return False

def start_stage(page, stage_num=1, diff="EASY"):
    """ステージを開始"""
    try:
        page.evaluate(f"() => window.DOOM8_API.startStage({stage_num}, '{diff}')")
        time.sleep(1)  # 開始待機
        return True
    except Exception as e:
        print(f"ステージ開始エラー: {e}")
        return False

# ========== メインループ ==========
def main():
    print("=" * 50)
    print("MINI DOOM PRO - AI Bot")
    print("=" * 50)
    print(f"Ollama: {OLLAMA_URL}")
    print(f"モデル: {OLLAMA_MODEL}")
    print(f"ゲーム: {GAME_FILE}")
    print()

    # Ollama接続確認
    try:
        requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        print("✓ Ollama接続OK")
    except:
        print("✗ Ollamaに接続できません。`ollama serve` を起動してください。")
        sys.exit(1)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)  # headless=Falseで画面表示
        page = browser.new_page()

        # ゲームファイルを開く
        import os
        game_path = os.path.abspath(GAME_FILE)
        page.goto(f"file://{game_path}")
        print(f"✓ ゲーム読み込み: {game_path}")
        time.sleep(2)

        # API確認
        try:
            page.wait_for_function("() => window.DOOM8_API !== undefined", timeout=5000)
            print("✓ DOOM8_API利用可能")
        except:
            print("✗ DOOM8_APIが見つかりません")
            browser.close()
            sys.exit(1)

        # ステージ1を開始
        print("\nステージ1を開始...")
        start_stage(page, 1, "EASY")
        time.sleep(2)

        # メインループ
        stage_num = 1
        while True:
            state = get_game_state(page)
            if not state:
                time.sleep(1)
                continue

            # ゲームオーバー or クリア
            if state['mode'] == 'gameover':
                print(f"\n💀 GAME OVER - Stage {state['currentStageNum']}")
                stage_num += 1
                if stage_num > MAX_STAGES:
                    print("🏆 全ステージクリア！")
                    break
                print(f"次のステージ {stage_num} に進みます...")
                start_stage(page, stage_num, "EASY")
                time.sleep(2)
                continue

            if state['mode'] == 'clear':
                print(f"\n✅ STAGE {state['currentStageNum']} CLEAR!")
                stage_num = state['currentStageNum'] + 1
                if stage_num > MAX_STAGES:
                    print("🏆 全ステージクリア！")
                    break
                print(f"次のステージ {stage_num} に進みます...")
                start_stage(page, stage_num, "EASY")
                time.sleep(2)
                continue

            if state['mode'] != 'playing':
                time.sleep(0.5)
                continue

            # AIに判断を仰ぐ
            action = ask_ollama(state)
            print(f"[Stage {state['currentStageNum']}] HP:{state['player']['hp']:.0f} Ammo:{state['player']['ammo']} Enemies:{len(state['enemies'])} → {action}")

            send_command(page, action)
            time.sleep(DECISION_INTERVAL)

        browser.close()
        print("\nボット終了")

if __name__ == "__main__":
    main()
