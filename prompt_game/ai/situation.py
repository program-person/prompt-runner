"""ゲームの状況を、AI が読める文章にする。

渡すのはプレイヤーの位置・近くのコイン・体の性能だけ。地形（穴・段差・浮いた足場）とゴールの位置、地図は渡さない。
位置は「ステージの左端から何列目か」（絶対位置）で書く。行動の move もこの列番号で指定させる。
"""

import math
from dataclasses import dataclass

from prompt_game import settings
from prompt_game.intent import PlayerState
from prompt_game.level import Level

# コインを知らせる範囲（プレイヤーの列から左右に何列まで）
LOOK_BEHIND_TILES = 4
LOOK_AHEAD_TILES = 24


@dataclass(frozen=True)
class Physics:
    """AI に伝える体の性能（単位はタイル）。"""

    run_tiles_per_second: float
    high_jump_height_tiles: float
    high_jump_distance_tiles: float
    low_jump_height_tiles: float


def jump_physics(low_jump_hold_seconds: float) -> Physics:
    """設定値からジャンプの高さ・距離の目安を計算する（設定を変えても説明がずれないように）。"""
    tile = settings.TILE_SIZE
    gravity = settings.GRAVITY
    speed = settings.JUMP_SPEED
    # 物理の公式：初速 v で真上に投げたときの最高点の高さ = v² / (2 × 重力)
    high_height = speed**2 / (2 * gravity)
    # 跳んでから同じ高さに戻るまでの時間 = 2 × v / 重力
    airtime = 2 * speed / gravity
    # 低いジャンプ：少しだけ押してから離すと、その時点の上昇速度に JUMP_CUT_MULTIPLIER がかかる
    rise_while_held = speed * low_jump_hold_seconds - 0.5 * gravity * low_jump_hold_seconds**2
    speed_after_cut = (speed - gravity * low_jump_hold_seconds) * settings.JUMP_CUT_MULTIPLIER
    low_height = rise_while_held + speed_after_cut**2 / (2 * gravity)
    # ピクセルをタイルの大きさで割って、「何マス分か」に直して返す
    return Physics(
        run_tiles_per_second=settings.MOVE_SPEED / tile,
        high_jump_height_tiles=high_height / tile,
        high_jump_distance_tiles=settings.MOVE_SPEED * airtime / tile,
        low_jump_height_tiles=low_height / tile,
    )


def player_column(player: PlayerState) -> int:
    """プレイヤーの足元が左から何列目にいるか。"""
    return math.floor(player.feet_x / settings.TILE_SIZE)


def describe_situation(level: Level, player: PlayerState, low_jump_hold_seconds: float) -> str:
    """AI に渡す状況の文章（Markdown 風）を作る。"""
    tile = settings.TILE_SIZE
    column_now = player_column(player)
    # 足元のタイルの行（プレイヤーが立っている地面の行）。コインの高さの基準にする
    feet_row = math.floor((player.feet_y + 1) / tile)
    body_row = feet_row - 1

    # 近くの範囲（左 4 列〜右 24 列）にあるコインだけを、(列, 高さ) にして左から順に並べる
    first_column = max(0, column_now - LOOK_BEHIND_TILES)
    last_column = min(level.columns - 1, column_now + LOOK_AHEAD_TILES)
    coins = sorted((column, body_row - row + 1) for column, row in level.coins if first_column <= column <= last_column)
    # コインがなければ "なし" と書く（空の文字列は偽として扱われるので or の右側が使われる）
    coin_text = "、".join(f"列 {column}（高さ {height}）" for column, height in coins) or "なし"

    physics = jump_physics(low_jump_hold_seconds)

    lines = [
        "## プレイヤー",
        f"- 今いる列: {column_now}（ステージは列 0〜{level.columns - 1}。右へ進むほど列番号が大きい）",
        f"## コイン（高さは今の足元を 0 とする）: {coin_text}",
        "## 体の性能",
        # :.1f は小数第 1 位まで表示する書式
        f"- 走る速さ: 1 秒に約 {physics.run_tiles_per_second:.1f} 列",
        f"- 高いジャンプ: 高さ約 {physics.high_jump_height_tiles:.1f} タイル、走りながらなら横に約 {physics.high_jump_distance_tiles:.1f} 列進む",
        f"- 低いジャンプ: 高さ約 {physics.low_jump_height_tiles:.1f} タイル",
    ]
    # 行を改行でつないで 1 つの文章にする
    return "\n".join(lines)
