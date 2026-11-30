"""ゲーム全体の設定値。数値を調整したいときはここだけ触ればよい。

ここにある値は「定数」（ゲーム中に変わらない値）。慣習として大文字の名前にしている。
"""

import pygame

# --- 画面 ---
# 低解像度で描いて整数倍に拡大することで、ドット絵をにじませずに表示する
GAME_WIDTH = 320  # ゲーム画面の幅（ピクセル）
GAME_HEIGHT = 180  # ゲーム画面の高さ（ピクセル）
WINDOW_SCALE = 4  # ウィンドウは 320×180 の 4 倍 = 1280×720 になる
WINDOW_TITLE = "Prompt Runner"
TARGET_FPS = 60  # 1 秒に画面を描き直す回数の目標
# ウィンドウが裏に回るなどで 1 フレームが極端に長くなったとき、すり抜けを防ぐための上限
MAX_FRAME_SECONDS = 1 / 20

TILE_SIZE = 16  # ステージの 1 マス（タイル）の大きさ。16×16 ピクセル

# --- 物理（単位はピクセル/秒） ---
GRAVITY = 900.0  # 重力。毎秒これだけ下向きの速さが増える
MAX_FALL_SPEED = 400.0  # 落ちる速さの上限
MOVE_SPEED = 95.0  # 歩く（走る）速さ
# 地上と空中で加速を変えると、空中でも少しだけ方向を変えられる操作感になる
GROUND_ACCELERATION = 900.0
AIR_ACCELERATION = 500.0
JUMP_SPEED = 310.0  # ジャンプした瞬間の上向きの速さ
# ジャンプボタンを早く離したとき、上昇速度にこの倍率をかけて低いジャンプにする
JUMP_CUT_MULTIPLIER = 0.45
# 足場から落ちた直後でもジャンプできる猶予（崖際のジャンプが失敗しにくくなる）
COYOTE_SECONDS = 0.08

# プレイヤーの当たり判定（絵より少し小さくして、引っかかりにくくする）
PLAYER_HITBOX_WIDTH = 10
PLAYER_HITBOX_HEIGHT = 14

# --- 見た目 ---
# 使うキャラクターの名前。pixel_art.CHARACTERS のキー、または assets/characters/ のフォルダ名
PLAYER_CHARACTER = "hero"
RUN_ANIMATION_FPS = 10  # 走るアニメーションの絵を 1 秒に何枚切り替えるか
COIN_BOB_PIXELS = 2  # コインが上下にふわふわ動く幅
COIN_BOB_SPEED = 4.0  # コインがふわふわ動く速さ

# --- キー割り当て ---
# 複数のキーを並べると、どれを押しても同じ動きになる（矢印キーと WASD など）
KEYS_LEFT = (pygame.K_LEFT, pygame.K_a)
KEYS_RIGHT = (pygame.K_RIGHT, pygame.K_d)
KEYS_JUMP = (pygame.K_SPACE, pygame.K_UP, pygame.K_w)
KEY_RESTART = pygame.K_r
KEY_QUIT = pygame.K_ESCAPE
# キーボードでの移動をオン・オフする（AI だけで動かしたいときにオフにする）
KEY_TOGGLE_KEYBOARD = pygame.K_k
KEYBOARD_CONTROL_ENABLED_AT_START = True
