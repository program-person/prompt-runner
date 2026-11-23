"""ゲーム全体の設定値。数値を調整したいときはここだけ触ればよい。"""

import pygame

# --- 画面 ---
# 低解像度で描いて整数倍に拡大することで、ドット絵をにじませずに表示する
GAME_WIDTH = 320
GAME_HEIGHT = 180
WINDOW_SCALE = 4
WINDOW_TITLE = "Prompt Runner"
TARGET_FPS = 60
# ウィンドウが裏に回るなどで 1 フレームが極端に長くなったとき、すり抜けを防ぐための上限
MAX_FRAME_SECONDS = 1 / 20

TILE_SIZE = 16

# --- 物理（単位はピクセル/秒） ---
GRAVITY = 900.0
MAX_FALL_SPEED = 400.0
MOVE_SPEED = 95.0
# 地上と空中で加速を変えると、空中でも少しだけ方向を変えられる操作感になる
GROUND_ACCELERATION = 900.0
AIR_ACCELERATION = 500.0
JUMP_SPEED = 310.0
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
RUN_ANIMATION_FPS = 10
COIN_BOB_PIXELS = 2
COIN_BOB_SPEED = 4.0

# --- キー割り当て ---
KEYS_LEFT = (pygame.K_LEFT, pygame.K_a)
KEYS_RIGHT = (pygame.K_RIGHT, pygame.K_d)
KEYS_JUMP = (pygame.K_SPACE, pygame.K_UP, pygame.K_w)
KEY_RESTART = pygame.K_r
KEY_QUIT = pygame.K_ESCAPE
# キーボードでの移動をオン・オフする（AI だけで動かしたいときにオフにする）
KEY_TOGGLE_KEYBOARD = pygame.K_k
KEYBOARD_CONTROL_ENABLED_AT_START = True
