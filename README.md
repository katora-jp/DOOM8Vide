# MINI DOOM PRO - AI Bot Setup

ローカルAI（Ollama）にMINI DOOM PROを自動プレイさせる(bot)

## 必要なもの

- Python 3.8+
- Ollama（https://ollama.com/）
- Playwright

## 設定手順

### 1. Ollamaのインストールとモデル取得

```bash
# Ollamaをインストール（https://ollama.com/から）
# モデルをダウンロード
ollama pull qwen2.5:7b

# Ollamaサーバーを起動
ollama serve
```

### 2. Python依存関係のインストール

```bash
pip install playwright requests
playwright install chromium
```

### 3. ファイル配置

以下の3ファイルを同じディレクトリに置く：
- `DOOM8.html` - ゲーム本体
- `doom8_bot.py` - AIボット
- `README.md` - このファイル

### 4. ボット実行

```bash
python doom8_bot.py
```

## カスタマイズ

`doom8_bot.py`の設定を変更：

```python
OLLAMA_MODEL = "qwen2.5:7b"  # 使用するモデル
DECISION_INTERVAL = 0.5      # AI判断間隔（秒）
```

## 動作

1. ブラウザでゲームが開く
2. AIがゲーム状態を分析
3. Ollamaに判断を仰ぐ
4. アクション（移動・発射など）を実行
5. ステージクリア/ゲームオーバーで次のステージへ
