"""ゲームの状況を、AI が読める文章にする。

小さいモデルは文字の地図からマスを数えるのが苦手なので、穴や段差の位置はゲーム側で計算して添える。
位置はすべて「ステージの左端から何列目か」（絶対位置）で書く。行動の move もこの列番号で指定させる。
"""

import math
from dataclasses import dataclass

from prompt_game import settings
from prompt_game.intent import PlayerState
from prompt_game.level import Level

LOOK_BEHIND_TILES = 4
LOOK_AHEAD_TILES = 24
# 足元より上をどこまで「段差」「浮いた足場」として見るか
MAX_STEP_SEARCH_TILES = 6


@dataclass(frozen=True)
class Physics:
    run_tiles_per_second: float
    high_jump_height_tiles: float
    high_jump_distance_tiles: float
    low_jump_height_tiles: float


def jump_physics(low_jump_hold_seconds: float) -> Physics:
    """設定値からジャンプの高さ・距離の目安を計算する（設定を変えても説明がずれないように）。"""
    tile = settings.TILE_SIZE
    gravity = settings.GRAVITY
    speed = settings.JUMP_SPEED
    high_height = speed**2 / (2 * gravity)
    airtime = 2 * speed / gravity
    # 低いジャンプ：少しだけ押してから離すと、その時点の上昇速度に JUMP_CUT_MULTIPLIER がかかる
    rise_while_held = speed * low_jump_hold_seconds - 0.5 * gravity * low_jump_hold_seconds**2
    speed_after_cut = (speed - gravity * low_jump_hold_seconds) * settings.JUMP_CUT_MULTIPLIER
    low_height = rise_while_held + speed_after_cut**2 / (2 * gravity)
    return Physics(
        run_tiles_per_second=settings.MOVE_SPEED / tile,
        high_jump_height_tiles=high_height / tile,
        high_jump_distance_tiles=settings.MOVE_SPEED * airtime / tile,
        low_jump_height_tiles=low_height / tile,
    )


def _column_kind(level: Level, column: int, feet_row: int) -> str:
    """その列を歩いたときに何があるか（今の足元の高さを基準にする）。"""
    if level.is_solid(column, feet_row - 1):
        height = 0
        while height < MAX_STEP_SEARCH_TILES and level.is_solid(column, feet_row - 1 - height):
            height += 1
        return f"{height}段高い"
    for row in range(feet_row, level.rows):
        if level.is_solid(column, row):
            drop = row - feet_row
            return "平ら" if drop == 0 else f"{drop}段低い"
    return "穴"


def _platform_height(level: Level, column: int, feet_row: int) -> int | None:
    """頭上に浮いている足場があれば、今の足元からの高さ（タイル）を返す。"""
    for height in range(2, MAX_STEP_SEARCH_TILES + 1):
        row = feet_row - height
        if row < 0:
            break
        if level.is_solid(column, row) and not level.is_solid(column, row + 1):
            return height
    return None


def _ranges(items: list[tuple[int, str]]) -> list[str]:
    """同じ内容が続く列をまとめる。例: [(20,'穴'),(21,'穴')] → ['  列 20〜21: 穴（幅 2）']"""
    lines = []
    start = 0
    while start < len(items):
        end = start
        while end + 1 < len(items) and items[end + 1][1] == items[start][1]:
            end += 1
        first, last = items[start][0], items[end][0]
        span = f"列 {first}" if first == last else f"列 {first}〜{last}"
        suffix = f"（幅 {last - first + 1}）" if items[start][1] == "穴" else ""
        lines.append(f"  {span}: {items[start][1]}{suffix}")
        start = end + 1
    return lines


def player_column(player: PlayerState) -> int:
    return math.floor(player.feet_x / settings.TILE_SIZE)


def describe_situation(level: Level, player: PlayerState, low_jump_hold_seconds: float) -> str:
    tile = settings.TILE_SIZE
    column_now = player_column(player)
    # 足元のタイルの行（プレイヤーが立っている地面の行）
    feet_row = math.floor((player.feet_y + 1) / tile)
    body_row = feet_row - 1

    first_column = max(0, column_now - LOOK_BEHIND_TILES)
    last_column = min(level.columns - 1, column_now + LOOK_AHEAD_TILES)
    visible_columns = range(first_column, last_column + 1)
    goal_column = level.goal_rect.x // tile
    goal_row = level.goal_rect.bottom // tile - 1

    # --- 地図（上 2 行は列番号の十の位と一の位） ---
    map_lines = [
        "".join(str(column // 10 % 10) for column in visible_columns),
        "".join(str(column % 10) for column in visible_columns),
    ]
    for row in range(level.rows):
        chars = []
        for column in visible_columns:
            if column == column_now and row == body_row:
                chars.append("@")
            elif level.is_solid(column, row):
                chars.append("#")
            elif (column, row) in level.coins:
                chars.append("o")
            elif column == goal_column and row == goal_row:
                chars.append("F")
            else:
                chars.append(".")
        map_lines.append("".join(chars))

    terrain = [(column, _column_kind(level, column, feet_row)) for column in visible_columns if column != column_now]
    platforms = []
    for column in visible_columns:
        height = _platform_height(level, column, feet_row)
        if height is not None:
            platforms.append((column, f"高さ {height} の浮いた足場（下はくぐれる）"))

    coins = sorted((column, body_row - row + 1) for column, row in level.coins if column in visible_columns)
    coin_text = "、".join(f"列 {column}（高さ {height}）" for column, height in coins) or "なし"
    goal_text = f"列 {goal_column}" + ("" if goal_column in visible_columns else "（まだ見えない。右へ進むと見える）")

    physics = jump_physics(low_jump_hold_seconds)

    lines = [
        "## プレイヤー",
        f"- 今いる列: {column_now}（ステージは列 0〜{level.columns - 1}。右へ進むほど列番号が大きい）",
        f"- 地面に{'立っている' if player.on_ground else 'いない（空中）'}",
        "",
        f"## 地形（見えている列 {first_column}〜{last_column}。高さは今の足元が基準）",
        *_ranges(terrain),
        "",
        "## 浮いた足場",
        *(_ranges(platforms) or ["  なし"]),
        "",
        f"## コイン（高さは今の足元を 0 とする）: {coin_text}",
        f"## ゴールの旗: {goal_text}",
        "",
        "## 地図（@ = プレイヤー, # = 地面やブロック, o = コイン, F = ゴール, . = 空間。一番下が . の列は穴）",
        *map_lines,
        "",
        "## 体の性能",
        f"- 走る速さ: 1 秒に約 {physics.run_tiles_per_second:.1f} 列",
        f"- 高いジャンプ: 高さ約 {physics.high_jump_height_tiles:.1f} タイル、走りながらなら横に約 {physics.high_jump_distance_tiles:.1f} 列進む",
        f"- 低いジャンプ: 高さ約 {physics.low_jump_height_tiles:.1f} タイル",
    ]
    return "\n".join(lines)
