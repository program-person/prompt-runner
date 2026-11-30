# pygame の動作確認用の小さなサンプル。本編のゲーム（main.py）とは関係なく、単独で動く。
# 矢印キーで緑の四角を上下左右に動かせる。

import sys
import pygame

# pygame の機能（画面・キー入力など）を使えるようにする
pygame.init()
# 横 640、縦 480 ピクセルのウィンドウを作る
screen = pygame.display.set_mode((640, 480))
pygame.display.set_caption("Pygame サンプル")
# フレームレート（1 秒に何回画面を描き直すか）を調整するための時計
clock = pygame.time.Clock()

# プレイヤーの四角。Rect(左上の x, 左上の y, 幅, 高さ)
player = pygame.Rect(300, 220, 40, 40)
# 1 フレームで動くピクセル数
speed = 5

running = True
# ゲームループ：ウィンドウが閉じられるまで「入力 → 動かす → 描く」を繰り返す
while running:
    # たまったイベント（キーを押した、ウィンドウの × を押した など）を 1 つずつ取り出す
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

    # 今押されているキーの一覧。押されているキーは True になる
    keys = pygame.key.get_pressed()
    if keys[pygame.K_LEFT]:
        player.x -= speed
    if keys[pygame.K_RIGHT]:
        player.x += speed
    if keys[pygame.K_UP]:
        player.y -= speed
    if keys[pygame.K_DOWN]:
        player.y += speed

    # 四角が画面の外に出ないよう、画面の内側に押し戻す
    player.clamp_ip(screen.get_rect())

    # 画面を黒っぽい色で塗りつぶしてから、四角を描く
    screen.fill((30, 30, 30))
    pygame.draw.rect(screen, (0, 200, 120), player)
    # 描いた内容を実際のウィンドウに表示する
    pygame.display.flip()
    # 1 秒に 60 回を超えないよう待つ
    clock.tick(60)

pygame.quit()
sys.exit()
