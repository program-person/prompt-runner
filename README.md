# Prompt Runner

日本語で指示を打つと、AI（Gemini）がキャラクターを動かす横スクロールの 2D アクションゲームです。
キーボードでも操作できます。

AI に渡すのは、プレイヤーの位置、近くのコイン、体の性能だけです。穴や段差、ゴールの位置は伝えません。
画面を見て「3 マス右へ進んで、高く跳んで」のように、距離とタイミングを言葉で伝えるのがこのゲームの遊び方です。

## 必要なもの

- Windows（日本語フォントに Windows の標準フォントを使います）
- Python 3.14
- Gemini API のキー（[Google AI Studio](https://aistudio.google.com/api-keys) で発行します）

## はじめかた

1. 仮想環境を作り、必要なライブラリを入れます。

   ```powershell
   python -m venv .venv
   ```

   ```powershell
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. `.env.example` をコピーして `.env` を作り、`GEMINI_API_KEY=` の後ろに API キーを書きます。

   ```powershell
   Copy-Item .env.example .env
   ```

   `.env` は git に入りません（`.gitignore` で除外しています）。

3. ゲームを起動します。

   ```powershell
   .venv\Scripts\python.exe main.py
   ```

API キーがなくてもキーボードで遊べます。その場合、AI に指示を送るとエラーが表示されます。

## 操作

| キー | 動き |
| --- | --- |
| ← → / A D | 左右に移動 |
| Space / ↑ / W | ジャンプ（長く押すほど高く跳ぶ） |
| Enter | AI への入力欄を開く。もう一度 Enter で送信 |
| Esc | 入力欄を閉じる（入力欄が閉じているときはゲームを終了） |
| K | キーボードでの移動のオン・オフ（AI だけで遊びたいときはオフ） |
| R | 最初からやり直す |

### AI への指示の例

- 「3 マス右へ進んで」
- 「ここで高く跳んで、そのまま右へ進んで」
- 「少し右へ進んでから、小さく跳んで」

AI は行動の列（歩く・跳ぶ・待つ）をまとめて返し、ゲームはそれを順に実行します。
実行中に新しい指示を送ると、前の計画は取り消されます。穴に落ちると、計画は中止になります。

## 設定

`.env` で使う Gemini のモデルを変えられます。

| 項目 | 意味 |
| --- | --- |
| `GEMINI_API_KEY` | Gemini API のキー（必須） |
| `GEMINI_MODEL` | 最初に使うモデル。書かなければ `gemini-3.5-flash-lite` |
| `GEMINI_FALLBACK_MODELS` | 回数制限などで使えないときに、順に切り替えるモデル（カンマ区切り） |

速さや重力、ジャンプの高さ、キーの割り当ては [prompt_game/settings.py](prompt_game/settings.py) で変えられます。

## フォルダの構成

```
main.py                     起動用
hello.py                    pygame の動作確認用サンプル（ゲーム本体とは関係なし）
prompt_game/
  app.py                    ゲームループ（入力 → 更新 → 描画）。全体の司令塔
  settings.py               画面サイズ・物理の数値・キーの割り当て
  intent.py                 操作役からプレイヤーへ渡す「させたいこと」のデータ
  player.py                 プレイヤーの動き・当たり判定・アニメーション
  level.py                  ステージ（足場・コイン・ゴール）
  level_data.py             ステージの地図（文字で書いたもの）
  camera.py                 プレイヤーを追うカメラ
  background.py             空・雲・山の背景
  hud.py                    コイン数などの表示
  controllers/              操作役（キーボード版と AI の計画を実行する版）
  ai/                       Gemini への問い合わせと、返事の読み取り
  ui/prompt_box.py          日本語の入力欄と、AI の返事の表示
  graphics/                 ドット絵のデータと、絵の読み込み
```

コードにはプログラミングを始めたばかりの人でも処理を追えるよう、コメントを付けています。
最初に読むなら [prompt_game/app.py](prompt_game/app.py) から始めると全体の流れがつかめます。

設計の考え方や「やらないこと」は [DESIGN.md](DESIGN.md) にまとめています。

## 絵の差し替え

キャラクターやタイルの絵は、PNG を `assets/` に置くと差し替えられます（コードの変更は不要です）。
ファイル名の決まりは [DESIGN.md の「絵の差し替え方」](DESIGN.md#絵の差し替え方) を見てください。

## ステージの作り方

ステージは [prompt_game/level_data.py](prompt_game/level_data.py) に、1 文字 = 1 マスで書きます。

| 文字 | 意味 |
| --- | --- |
| `.` | 空白 |
| `G` / `D` / `B` | 足場（草・土・レンガ） |
| `C` | コイン |
| `P` | スタート位置（1 つだけ） |
| `F` | ゴールの旗（1 つだけ） |

すべての行の長さをそろえてください。そろっていないと、起動時にエラーになります。
