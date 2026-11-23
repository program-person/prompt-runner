"""プレイヤー。PlayerIntent を受け取って動く。誰が操作しているかは知らない。"""

import pygame

from prompt_game import settings
from prompt_game.graphics.sprite_loader import CharacterSprites
from prompt_game.intent import PlayerIntent, PlayerState
from prompt_game.level import Level

# 走りアニメーションに切り替える速さ。止まりかけの小さな速度で足踏みしないようにする
RUN_ANIMATION_MIN_SPEED = 10.0


def _approach(current: float, target: float, max_step: float) -> float:
    """current を target に向けて最大 max_step だけ近づける。"""
    if current < target:
        return min(current + max_step, target)
    return max(current - max_step, target)


class Player:
    def __init__(self, sprites: CharacterSprites, start_feet: pygame.Vector2) -> None:
        self.sprites = sprites
        self.width = settings.PLAYER_HITBOX_WIDTH
        self.height = settings.PLAYER_HITBOX_HEIGHT
        self.respawn(start_feet)

    def respawn(self, feet: pygame.Vector2) -> None:
        # 位置は当たり判定の左上を小数で持つ（秒単位の移動で端数が出るため）
        self.x = feet.x - self.width / 2
        self.y = feet.y - self.height
        self.velocity = pygame.Vector2(0, 0)
        self.on_ground = False
        self.facing_left = False
        self._seconds_since_grounded = 0.0
        self._jump_cut_applied = True
        self._animation_seconds = 0.0

    @property
    def hitbox(self) -> pygame.Rect:
        return pygame.Rect(round(self.x), round(self.y), self.width, self.height)

    def state(self) -> PlayerState:
        return PlayerState(feet_x=self.x + self.width / 2, feet_y=self.y + self.height, on_ground=self.on_ground)

    def update(self, intent: PlayerIntent, delta_seconds: float, level: Level) -> None:
        self._apply_horizontal_input(intent, delta_seconds)
        self._apply_jump(intent)

        self.velocity.y = min(self.velocity.y + settings.GRAVITY * delta_seconds, settings.MAX_FALL_SPEED)

        self._move_horizontally(delta_seconds, level)
        self._move_vertically(delta_seconds, level)
        self._update_grounded(level, delta_seconds)
        self._animation_seconds += delta_seconds

    def _apply_horizontal_input(self, intent: PlayerIntent, delta_seconds: float) -> None:
        move_x = max(-1, min(1, intent.move_x))
        if move_x != 0:
            self.facing_left = move_x < 0
        acceleration = settings.GROUND_ACCELERATION if self.on_ground else settings.AIR_ACCELERATION
        self.velocity.x = _approach(self.velocity.x, move_x * settings.MOVE_SPEED, acceleration * delta_seconds)

    def _apply_jump(self, intent: PlayerIntent) -> None:
        can_jump = self.on_ground or self._seconds_since_grounded <= settings.COYOTE_SECONDS
        if intent.jump and can_jump:
            self.velocity.y = -settings.JUMP_SPEED
            self.on_ground = False
            # 同じ猶予の間に 2 回跳べないようにする
            self._seconds_since_grounded = settings.COYOTE_SECONDS + 1
            self._jump_cut_applied = False
        # 上昇中にボタンを離したら一度だけ減速して、低いジャンプにする
        if not intent.jump_held and self.velocity.y < 0 and not self._jump_cut_applied:
            self.velocity.y *= settings.JUMP_CUT_MULTIPLIER
            self._jump_cut_applied = True

    def _move_horizontally(self, delta_seconds: float, level: Level) -> None:
        self.x += self.velocity.x * delta_seconds
        rect = self.hitbox
        for tile_rect in level.solid_rects_near(rect):
            if not rect.colliderect(tile_rect):
                continue
            if self.velocity.x > 0:
                rect.right = tile_rect.left
            elif self.velocity.x < 0:
                rect.left = tile_rect.right
            self.x = rect.x
            self.velocity.x = 0

    def _move_vertically(self, delta_seconds: float, level: Level) -> None:
        self.y += self.velocity.y * delta_seconds
        rect = self.hitbox
        for tile_rect in level.solid_rects_near(rect):
            if not rect.colliderect(tile_rect):
                continue
            if self.velocity.y > 0:
                rect.bottom = tile_rect.top
            elif self.velocity.y < 0:
                rect.top = tile_rect.bottom
            self.y = rect.y
            self.velocity.y = 0

    def _update_grounded(self, level: Level, delta_seconds: float) -> None:
        # 端数の丸めで 1 フレームだけ浮いたと判定されないよう、1 ピクセル下を調べる
        probe = self.hitbox.move(0, 1)
        self.on_ground = self.velocity.y >= 0 and any(
            probe.colliderect(tile_rect) for tile_rect in level.solid_rects_near(probe)
        )
        if self.on_ground:
            self._seconds_since_grounded = 0.0
        else:
            self._seconds_since_grounded += delta_seconds

    # --- 描画 ---

    def _current_frame(self) -> pygame.Surface:
        if not self.on_ground:
            return self.sprites.frame("jump", 0, self.facing_left)
        if abs(self.velocity.x) > RUN_ANIMATION_MIN_SPEED:
            frame_index = int(self._animation_seconds * settings.RUN_ANIMATION_FPS)
            return self.sprites.frame("run", frame_index, self.facing_left)
        return self.sprites.frame("idle", 0, self.facing_left)

    def draw(self, surface: pygame.Surface, camera_offset: pygame.Vector2) -> None:
        image = self._current_frame()
        rect = self.hitbox
        # 絵の大きさが変わっても足元がずれないよう、足元の中央を合わせる
        draw_x = rect.centerx - image.get_width() // 2 - int(camera_offset.x)
        draw_y = rect.bottom - image.get_height() - int(camera_offset.y)
        surface.blit(image, (draw_x, draw_y))
