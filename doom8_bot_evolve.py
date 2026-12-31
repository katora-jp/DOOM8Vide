#!/usr/bin/env python3
"""
MINI DOOM PRO - Evolutionary Profile Training
遺伝的アルゴリズムでプレイヤーの性格プロファイルを進化させる。
Ollama + 進化戦略で学習。
"""

import time
import sys
import os
import math
import random
import requests
from playwright.sync_api import sync_playwright

# ========== 設定 ==========
OLLAMA_URL = "http://localhost:11434"
OLLAMA_MODEL = "qwen3.5:2b"
GAME_FILE = "DOOM8.html"

# 進化パラメータ
POPULATION_SIZE = 6       # 各世代の個体数
EPISODES_PER_INDIVIDUAL = 2  # 個体あたりのエピソード数
GENERATIONS = 10          # 世代数
ELITE_COUNT = 2           # エリート（そのまま次世代に残す）数

# 遺伝子（8次元、0-1の範囲）
# [idealRange, flank, aggression, prediction, sync, cover, lunge, caution]
GENE_NAMES = ["idealRange", "flank", "aggression", "prediction", "sync", "cover", "lunge", "caution"]

# ========== 遺伝子操作 ==========
def random_genes():
    """ランダムな遺伝子を生成"""
    return [random.random() for _ in range(8)]

def genes_to_profile(genes):
    """遺伝子を自然言語プロファイルに変換"""
    ideal, flank, aggr, pred, sync, cover, lunge, caution = genes
    
    range_desc = "近距離" if ideal < 0.33 else "中距離" if ideal < 0.66 else "遠距離"
    aggr_desc = "非常に攻撃的" if aggr > 0.7 else "攻撃的" if aggr > 0.4 else "慎重"
    caution_desc = "攻撃的" if caution < 0.3 else "バランス" if caution < 0.6 else "非常に慎重"
    
    return f"""性格:{range_desc}・{aggr_desc}・{caution_desc}
理想射程:{ideal:.1f} 攻撃性:{aggr:.1f} 慎重さ:{caution:.1f} 側面:{flank:.1f} 予測:{pred:.1f}"""

def genes_to_prompt(genes, state):
    """遺伝子 + ゲーム状態からプロンプト生成"""
    profile = genes_to_profile(genes)
    enemies = state['enemies']
    visible = [e for e in enemies if e.get('visible', False)]
    
    nearest_dist = 999
    if enemies:
        nearest = min(enemies, key=lambda e: 
            (e['x']-state['player']['x'])**2 + (e['y']-state['player']['y'])**2)
        nearest_dist = math.sqrt(
            (nearest['x']-state['player']['x'])**2 + 
            (nearest['y']-state['player']['y'])**2)
    
    return f"""{profile}
HP:{state['player']['hp']:.0f} 弾:{state['player']['ammo']} 敵:{len(enemies)} 見え:{len(visible)} 距離:{nearest_dist:.1f}
操作(forward/backward/left/right/turnLeft/turnRight/fire/jump): """

def crossover(parent1, parent2):
    """交叉：2つの親から子を生成"""
    child = []
    for i in range(8):
        if random.random() < 0.5:
            child.append(parent1[i])
        else:
            child.append(parent2[i])
    return child

def mutate(genes, rate=0.1):
    """突然変異"""
    mutated = genes[:]
    for i in range(8):
        if random.random() < rate:
            mutated[i] = random.random()
    return mutated

# ========== Ollama連携 ==========
def ask_ollama(prompt):
    """Ollamaに判断を仰ぐ"""
    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.3, "num_predict": 3, "top_k": 5}
            },
            timeout=15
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
    return None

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

def start_stage(page, num=1):
    try:
        page.evaluate("(n) => window.DOOM8_API.startStage(n, 'EASY')", num)
        time.sleep(0.5)
    except:
        pass

# ========== エピソード実行 ==========
def play_episode(page, genes, max_steps=200):
    """1エピソードプレイして結果を返す
    Returns: (win, steps, kills)
    """
    start_stage(page, 1)
    time.sleep(0.5)
    
    steps = 0
    kills = 0
    
    while steps < max_steps:
        state = get_state(page)
        if not state:
            time.sleep(0.1)
            continue
        
        if state['mode'] == 'gameover':
            return (False, steps, kills)
        
        if state['mode'] == 'clear':
            return (True, steps, kills)
        
        if state['mode'] != 'playing':
            time.sleep(0.1)
            continue
        
        # Ollamaに判断を仰ぐ
        prompt = genes_to_prompt(genes, state)
        action = ask_ollama(prompt)
        
        # フォールバック
        if not action:
            enemies = state['enemies']
            visible = [e for e in enemies if e.get('visible', False)]
            if visible and state['player']['ammo'] > 0:
                action = "fire"
            elif state['player']['hp'] < 30:
                action = "backward"
            else:
                action = "forward"
        
        send_command(page, action)
        steps += 1
        time.sleep(0.1)
    
    return (False, steps, kills)  # タイムアウト = 負け

# ========== 評価 ==========
def evaluate_individual(page, genes):
    """個体の適応度を評価（勝率）"""
    wins = 0
    for _ in range(EPISODES_PER_INDIVIDUAL):
        win, _, _ = play_episode(page, genes)
        if win:
            wins += 1
    return wins / EPISODES_PER_INDIVIDUAL

# ========== 進化ループ ==========
def evolve(page):
    """進化的アルゴリズムのメインループ"""
    print("=" * 60)
    print("MINI DOOM PRO - Evolutionary Profile Training")
    print("=" * 60)
    print(f"個体数: {POPULATION_SIZE}")
    print(f"エピソード/個体: {EPISODES_PER_INDIVIDUAL}")
    print(f"世代数: {GENERATIONS}")
    print(f"エリート: {ELITE_COUNT}")
    print()
    
    # 初期集団
    population = [random_genes() for _ in range(POPULATION_SIZE)]
    
    for generation in range(GENERATIONS):
        print(f"\n--- 世代 {generation} ---")
        
        # 評価
        fitness = []
        for i, genes in enumerate(population):
            print(f"  個体{i}: {genes_to_profile(genes).split(chr(10))[0]}")
            score = evaluate_individual(page, genes)
            fitness.append((score, genes))
            print(f"    勝率: {score:.2f}")
        
        # ソート（適応度順）
        fitness.sort(key=lambda x: x[0], reverse=True)
        
        print(f"\n  最良: 勝率 {fitness[0][0]:.2f}")
        print(f"  genes: {[f'{g:.2f}' for g in fitness[0][1]]}")
        
        # 次世代の生成
        new_population = []
        
        # エリートをそのまま残す
        for i in range(ELITE_COUNT):
            new_population.append(fitness[i][1])
        
        # 残りは交叉+突然変異
        while len(new_population) < POPULATION_SIZE:
            # トーナメント選択
            parent1 = random.choice(fitness[:POPULATION_SIZE//2])[1]
            parent2 = random.choice(fitness[:POPULATION_SIZE//2])[1]
            child = crossover(parent1, parent2)
            child = mutate(child)
            new_population.append(child)
        
        population = new_population
    
    # 最終結果
    print("\n" + "=" * 60)
    print("学習完了！最良のプロファイル:")
    print("=" * 60)
    best_genes = fitness[0][1]
    print(genes_to_profile(best_genes))
    print(f"\n遺伝子: {best_genes}")
    print(f"最終勝率: {fitness[0][0]:.2f}")

# ========== メイン ==========
def main():
    # Ollama確認
    try:
        requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        print("✓ Ollama OK")
    except:
        print("✗ Ollama接続失敗")
        sys.exit(1)
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)  # 高速化のためヘッドレス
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
        
        evolve(page)
        
        browser.close()
        print("\n学習終了")

if __name__ == "__main__":
    main()
