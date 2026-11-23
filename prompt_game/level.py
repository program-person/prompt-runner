"""タイルマップ。足場の当たり判定・コイン・ゴールを持つ。"""

import math

import pygame

from prompt_game import settings
from prompt_game.graphics import sprite_loader

EMPTY = "."
PLAYER_START = "P"
COIN = "C"
GOAL = "F"

# 足場になる文字 → 絵の名前
SOLID_TILES = {
    "G": "grass",
    "D": "dirt",
    "B": "brick",
}
KNOWN_CHARS = {EMPTY, PLAYER_START, COIN, GOAL, *SOLID_TILES}


class LevelError(Exception):
    """ステージのデータが壊れているとき。"""


class Level:
    def __init__(self, rows: list[str]) -> None:
        self._validate(rows)
        self.columns = len(rows[0])
        self.rows = len(rows)
        self.pixel_width = self.columns * settings.TILE_SIZE
        self.pixel_height = self.rows * settings.TILE_SIZE

        self._solid: list[list[str | None]] = []
        self._initial_coins: list[tuple[int, int]] = []
        player_start = None
        goal_cell = None

        for row_index, row in enumerate(rows):
            solid_row: list[str | None] = []
            for column_index, char in enumerate(row):
                solid_row.append(SOLID_TILES.get(char))
                if char == COIN:
                    self._initial_coins.append((column_index, row_index))
                elif char == PLAYER_START:
                    player_start = (column_index, row_index)
                elif char == GOAL:
                    goal_cell = (column_index, row_index)
            self._solid.append(solid_row)

        assert player_start is not None and goal_cell is not None  # _validate で確認済み
        tile = settings.TILE_SIZE
        # スタート位置はタイルの下辺の中央（プレイヤーの足元）
        self.player_start = pygame.Vector2(player_start[0] * tile + tile / 2, (player_start[1] + 1) * tile)

        self._tile_images = {name: sprite_loader.load_tile(name) for name in SOLID_TILES.values()}
        self._coin_image = sprite_loader.load_tile("coin")
        self._goal_image = sprite_loader.load_tile("goal")
        goal_bottom = (goal_cell[1] + 1) * tile
        # ゴールは旗の足元をタイルの下辺に合わせる。判定は支柱のあたりだけにする
        self.goal_rect = pygame.Rect(goal_cell[0] * tile, goal_bottom - self._goal_image.get_height(), tile, self._goal_image.get_height())

        self.coins: set[tuple[int, int]] = set()
        self.reset()

    @staticmethod
    def _validate(rows: list[str]) -> None:
        if not rows:
            raise LevelError("ステージが空です")
        width = len(rows[0])
        for row_index, row in enumerate(rows):
            if len(row) != width:
                raise LevelError(f"ステージの {row_index} 行目の長さが {len(row)} です（期待値 {width}）")
            unknown = set(row) - KNOWN_CHARS
            if unknown:
                raise LevelError(f"ステージの {row_index} 行目に知らない文字があります: {sorted(unknown)}")
        joined = "".join(rows)
        if joined.count(PLAYER_START) != 1:
            raise LevelError(f"スタート位置 {PLAYER_START!r} はちょうど 1 つ必要です（{joined.count(PLAYER_START)} 個）")
        if joined.count(GOAL) != 1:
            raise LevelError(f"ゴール {GOAL!r} はちょうど 1 つ必要です（{joined.count(GOAL)} 個）")

    def reset(self) -> None:
        self.coins = set(self._initial_coins)

    @property
    def total_coins(self) -> int:
        return len(self._initial_coins)

    # --- 当たり判定 ---

    def is_solid(self, column: int, row: int) -> bool:
        # 左右の端は壁扱いにしてステージの外へ出られないようにする。上下は空けておく（落下でミスにするため）
        if column < 0 or column >= self.columns:
            return True
        if row < 0 or row >= self.rows:
            return False
        return self._solid[row][column] is not None

    def solid_rects_near(self, rect: pygame.Rect) -> list[pygame.Rect]:
        """rect が重なりうるタイルのうち、足場のものを返す。"""
        tile = settings.TILE_SIZE
        first_column = math.floor(rect.left / tile)
        last_column = math.floor((rect.right - 1) / tile)
        first_row = math.floor(rect.top / tile)
        last_row = math.floor((rect.bottom - 1) / tile)
        rects = []
        for row in range(first_row, last_row + 1):
            for column in range(first_column, last_column + 1):
                if self.is_solid(column, row):
                    rects.append(pygame.Rect(column * tile, row * tile, tile, tile))
        return rects

    def collect_coins(self, rect: pygame.Rect) -> int:
        """rect に触れたコインを取り除き、取った数を返す。"""
        tile = settings.TILE_SIZE
        touched = {
            cell
            for cell in self.coins
            if rect.colliderect(pygame.Rect(cell[0] * tile + 4, cell[1] * tile + 3, tile - 8, tile - 6))
        }
        self.coins -= touched
        return len(touched)

    def reached_goal(self, rect: pygame.Rect) -> bool:
        return rect.colliderect(self.goal_rect)

    # --- 描画 ---

    def draw(self, surface: pygame.Surface, camera_offset: pygame.Vector2, elapsed_seconds: float) -> None:
        tile = settings.TILE_SIZE
        offset_x = int(camera_offset.x)
        offset_y = int(camera_offset.y)
        # 画面に映る範囲だけ描く
        first_column = max(0, offset_x // tile)
        last_column = min(self.columns - 1, (offset_x + surface.get_width()) // tile)
        first_row = max(0, offset_y // tile)
        last_row = min(self.rows - 1, (offset_y + surface.get_height()) // tile)

        for row in range(first_row, last_row + 1):
            for column in range(first_column, last_column + 1):
                tile_name = self._solid[row][column]
                if tile_name is not None:
                    surface.blit(self._tile_images[tile_name], (column * tile - offset_x, row * tile - offset_y))

        bob = round(math.sin(elapsed_seconds * settings.COIN_BOB_SPEED) * settings.COIN_BOB_PIXELS)
        for column, row in self.coins:
            if first_column <= column <= last_column:
                surface.blit(self._coin_image, (column * tile - offset_x, row * tile - offset_y + bob))

        surface.blit(self._goal_image, (self.goal_rect.x - offset_x, self.goal_rect.y - offset_y))
