"""タイルマップ。足場の当たり判定・コイン・ゴールを持つ。

ステージは文字の表（level_data.py）で書かれている。1 文字 = 1 マス（16×16 ピクセル）。
「列（column）」は左から何マス目か、「行（row）」は上から何マス目かを表す。
"""

import math

import pygame

from prompt_game import settings
from prompt_game.graphics import sprite_loader

# ステージの文字の意味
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
# ステージに使ってよい文字の一覧（これ以外の文字があればエラーにする）
KNOWN_CHARS = {EMPTY, PLAYER_START, COIN, GOAL, *SOLID_TILES}


class LevelError(Exception):
    """ステージのデータが壊れているとき。"""


class Level:
    def __init__(self, rows: list[str]) -> None:
        # 先にデータが正しいかを調べる。おかしければここでエラーにする
        self._validate(rows)
        self.columns = len(rows[0])  # 横のマス数
        self.rows = len(rows)  # 縦のマス数
        self.pixel_width = self.columns * settings.TILE_SIZE
        self.pixel_height = self.rows * settings.TILE_SIZE

        # 各マスが足場なら絵の名前、足場でなければ None を入れた 2 次元の表
        self._solid: list[list[str | None]] = []
        # 最初にコインがあるマス (列, 行) の一覧
        self._initial_coins: list[tuple[int, int]] = []
        player_start = None
        goal_cell = None

        # 文字の表を 1 マスずつ読んで、足場・コイン・スタート・ゴールを振り分ける
        for row_index, row in enumerate(rows):
            solid_row: list[str | None] = []
            for column_index, char in enumerate(row):
                # 足場の文字なら絵の名前、それ以外なら None（.get は見つからないと None を返す）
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

        # 絵を読み込む（PNG があれば PNG、なければドット絵から作る）
        self._tile_images = {name: sprite_loader.load_tile(name) for name in SOLID_TILES.values()}
        self._coin_image = sprite_loader.load_tile("coin")
        self._goal_image = sprite_loader.load_tile("goal")
        goal_bottom = (goal_cell[1] + 1) * tile
        # ゴールは旗の足元をタイルの下辺に合わせる。判定は支柱のあたりだけにする
        self.goal_rect = pygame.Rect(goal_cell[0] * tile, goal_bottom - self._goal_image.get_height(), tile, self._goal_image.get_height())

        # 今残っているコインのマス。set（重複なしの集まり）にして、取ったら消せるようにする
        self.coins: set[tuple[int, int]] = set()
        self.reset()

    # @staticmethod：self を使わない関数をクラスの中に置くための印
    @staticmethod
    def _validate(rows: list[str]) -> None:
        """ステージの文字列が正しい形かを調べ、おかしければ LevelError を投げる。"""
        if not rows:
            raise LevelError("ステージが空です")
        width = len(rows[0])
        for row_index, row in enumerate(rows):
            # すべての行が同じ長さか
            if len(row) != width:
                raise LevelError(f"ステージの {row_index} 行目の長さが {len(row)} です（期待値 {width}）")
            # 知らない文字が混ざっていないか（集合の引き算で、一覧にない文字だけを取り出す）
            unknown = set(row) - KNOWN_CHARS
            if unknown:
                raise LevelError(f"ステージの {row_index} 行目に知らない文字があります: {sorted(unknown)}")
        # スタートとゴールがちょうど 1 つずつあるか
        joined = "".join(rows)
        if joined.count(PLAYER_START) != 1:
            raise LevelError(f"スタート位置 {PLAYER_START!r} はちょうど 1 つ必要です（{joined.count(PLAYER_START)} 個）")
        if joined.count(GOAL) != 1:
            raise LevelError(f"ゴール {GOAL!r} はちょうど 1 つ必要です（{joined.count(GOAL)} 個）")

    def reset(self) -> None:
        """取ったコインを全部元に戻す。"""
        self.coins = set(self._initial_coins)

    @property
    def total_coins(self) -> int:
        """ステージにあるコインの総数。"""
        return len(self._initial_coins)

    # --- 当たり判定 ---

    def is_solid(self, column: int, row: int) -> bool:
        """そのマスが足場（通れない）なら True。"""
        # 左右の端は壁扱いにしてステージの外へ出られないようにする。上下は空けておく（落下でミスにするため）
        if column < 0 or column >= self.columns:
            return True
        if row < 0 or row >= self.rows:
            return False
        return self._solid[row][column] is not None

    def solid_rects_near(self, rect: pygame.Rect) -> list[pygame.Rect]:
        """rect が重なりうるタイルのうち、足場のものを返す。"""
        tile = settings.TILE_SIZE
        # ピクセルの座標をタイルの大きさで割って、何列目・何行目かに直す
        # （右端・下端は -1 しておかないと、ぴったり接しているだけの隣のマスまで入ってしまう）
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
        # コインの判定はマスより少し小さい四角にする（絵の丸い部分に合わせるため）
        touched = {
            cell
            for cell in self.coins
            if rect.colliderect(pygame.Rect(cell[0] * tile + 4, cell[1] * tile + 3, tile - 8, tile - 6))
        }
        # 触れたコインを残りのコインから取り除く
        self.coins -= touched
        return len(touched)

    def reached_goal(self, rect: pygame.Rect) -> bool:
        """rect がゴールの旗に触れていれば True。"""
        return rect.colliderect(self.goal_rect)

    # --- 描画 ---

    def draw(self, surface: pygame.Surface, camera_offset: pygame.Vector2, elapsed_seconds: float) -> None:
        """足場・コイン・ゴールを描く。"""
        tile = settings.TILE_SIZE
        offset_x = int(camera_offset.x)
        offset_y = int(camera_offset.y)
        # 画面に映る範囲だけ描く
        first_column = max(0, offset_x // tile)
        last_column = min(self.columns - 1, (offset_x + surface.get_width()) // tile)
        first_row = max(0, offset_y // tile)
        last_row = min(self.rows - 1, (offset_y + surface.get_height()) // tile)

        # 足場のタイル
        for row in range(first_row, last_row + 1):
            for column in range(first_column, last_column + 1):
                tile_name = self._solid[row][column]
                if tile_name is not None:
                    surface.blit(self._tile_images[tile_name], (column * tile - offset_x, row * tile - offset_y))

        # コイン。sin（波の形の関数）で時間とともに上下させ、ふわふわ浮いて見せる
        bob = round(math.sin(elapsed_seconds * settings.COIN_BOB_SPEED) * settings.COIN_BOB_PIXELS)
        for column, row in self.coins:
            if first_column <= column <= last_column:
                surface.blit(self._coin_image, (column * tile - offset_x, row * tile - offset_y + bob))

        # ゴールの旗
        surface.blit(self._goal_image, (self.goal_rect.x - offset_x, self.goal_rect.y - offset_y))
