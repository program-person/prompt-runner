"""プレイヤーを追うカメラ。ステージの外が映らないように範囲を制限する。"""

import pygame

from prompt_game import settings

# プレイヤーに追いつく速さ（1 秒あたり）。大きいほどぴったり追う
FOLLOW_SHARPNESS = 8.0
# プレイヤーを画面のやや左に置いて、進む先（右）を広く見せる
LOOK_AHEAD_RATIO = 0.4


class Camera:
    def __init__(self, level_width: int, level_height: int) -> None:
        self.level_width = level_width
        self.level_height = level_height
        self.offset = pygame.Vector2(0, 0)

    def _target_for(self, focus: pygame.Vector2) -> pygame.Vector2:
        target_x = focus.x - settings.GAME_WIDTH * LOOK_AHEAD_RATIO
        target_y = focus.y - settings.GAME_HEIGHT / 2
        max_x = max(0, self.level_width - settings.GAME_WIDTH)
        max_y = max(0, self.level_height - settings.GAME_HEIGHT)
        return pygame.Vector2(min(max(target_x, 0), max_x), min(max(target_y, 0), max_y))

    def snap_to(self, focus: pygame.Vector2) -> None:
        self.offset = self._target_for(focus)

    def update(self, focus: pygame.Vector2, delta_seconds: float) -> None:
        target = self._target_for(focus)
        blend = min(1.0, FOLLOW_SHARPNESS * delta_seconds)
        self.offset += (target - self.offset) * blend
