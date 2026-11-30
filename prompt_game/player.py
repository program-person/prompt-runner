"""プレイヤー。PlayerIntent を受け取って動く。誰が操作しているかは知らない。

毎フレームの動きは次の順で計算する。
  1. 左右の入力から横の速さを決める
  2. ジャンプの入力から縦の速さを決める
  3. 重力で下向きの速さを足す
  4. 横に動かして壁にめり込んだら押し戻す → 縦に動かして床・天井にめり込んだら押し戻す
  5. 地面に立っているかを調べる
横と縦を別々に動かすのは、どちらの向きでぶつかったかを分かりやすくするため。
"""

import pygame

from prompt_game import settings
from prompt_game.graphics.sprite_loader import CharacterSprites
from prompt_game.intent import PlayerIntent, PlayerState
from prompt_game.level import Level

# 走りアニメーションに切り替える速さ。止まりかけの小さな速度で足踏みしないようにする
RUN_ANIMATION_MIN_SPEED = 10.0


def _approach(current: float, target: float, max_step: float) -> float:
    """current を target に向けて最大 max_step だけ近づける。"""
    # 例：current=0, target=95, max_step=15 なら 15 を返す（いきなり最高速にせず、少しずつ加速する）
    if current < target:
        return min(current + max_step, target)
    return max(current - max_step, target)


class Player:
    def __init__(self, sprites: CharacterSprites, start_feet: pygame.Vector2) -> None:
        self.sprites = sprites  # キャラクターの絵（アニメーションごとのコマ）
        self.width = settings.PLAYER_HITBOX_WIDTH
        self.height = settings.PLAYER_HITBOX_HEIGHT
        self.respawn(start_feet)

    def respawn(self, feet: pygame.Vector2) -> None:
        """指定した足元の位置に、止まった状態で置き直す。"""
        # 位置は当たり判定の左上を小数で持つ（秒単位の移動で端数が出るため）
        self.x = feet.x - self.width / 2
        self.y = feet.y - self.height
        self.velocity = pygame.Vector2(0, 0)  # 速さ（x = 横、y = 縦。y は下向きがプラス）
        self.on_ground = False  # 地面に立っているか
        self.facing_left = False  # 左を向いているか（絵を反転するのに使う）
        self._seconds_since_grounded = 0.0  # 最後に地面にいたときからの秒数
        self._jump_cut_applied = True  # 低いジャンプにする減速をもう行ったか
        self._animation_seconds = 0.0  # アニメーションのコマを決めるための経過時間

    # @property を付けると、player.hitbox のように () なしで値として読める
    @property
    def hitbox(self) -> pygame.Rect:
        """当たり判定の四角。pygame.Rect は整数しか持てないので、位置を四捨五入する。"""
        return pygame.Rect(round(self.x), round(self.y), self.width, self.height)

    def state(self) -> PlayerState:
        """操作役に見せるための、今の様子のコピーを返す。"""
        return PlayerState(feet_x=self.x + self.width / 2, feet_y=self.y + self.height, on_ground=self.on_ground)

    def update(self, intent: PlayerIntent, delta_seconds: float, level: Level) -> None:
        """1 フレーム分動かす。delta_seconds は前のフレームからの経過秒数。"""
        self._apply_horizontal_input(intent, delta_seconds)
        self._apply_jump(intent)

        # 重力：下向きの速さを増やす。ただし上限（MAX_FALL_SPEED）を超えないようにする
        self.velocity.y = min(self.velocity.y + settings.GRAVITY * delta_seconds, settings.MAX_FALL_SPEED)

        self._move_horizontally(delta_seconds, level)
        self._move_vertically(delta_seconds, level)
        self._update_grounded(level, delta_seconds)
        self._animation_seconds += delta_seconds

    def _apply_horizontal_input(self, intent: PlayerIntent, delta_seconds: float) -> None:
        """左右の入力から、横の速さを目標の速さへ近づける。"""
        # 念のため -1〜1 の範囲に収める
        move_x = max(-1, min(1, intent.move_x))
        if move_x != 0:
            self.facing_left = move_x < 0
        # 空中では加速を弱くして、方向転換しにくくする
        acceleration = settings.GROUND_ACCELERATION if self.on_ground else settings.AIR_ACCELERATION
        # 目標の速さ：右なら +MOVE_SPEED、左なら -MOVE_SPEED、入力なしなら 0（だんだん止まる）
        self.velocity.x = _approach(self.velocity.x, move_x * settings.MOVE_SPEED, acceleration * delta_seconds)

    def _apply_jump(self, intent: PlayerIntent) -> None:
        """ジャンプの開始と、ボタンを早く離したときの低いジャンプを処理する。"""
        # 地面にいる、または地面を離れてすぐ（猶予の時間内）ならジャンプできる
        can_jump = self.on_ground or self._seconds_since_grounded <= settings.COYOTE_SECONDS
        if intent.jump and can_jump:
            # 上向きの速さを与える（y はマイナスが上）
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
        """横に動かし、壁のタイルにめり込んだら手前まで押し戻す。"""
        # 移動量 = 速さ × 時間
        self.x += self.velocity.x * delta_seconds
        rect = self.hitbox
        # 近くの足場タイルだけを調べる（全部のタイルを調べると遅いため）
        for tile_rect in level.solid_rects_near(rect):
            if not rect.colliderect(tile_rect):
                continue
            # 右に進んでいてぶつかった → 壁の左端にくっつける。左なら壁の右端にくっつける
            if self.velocity.x > 0:
                rect.right = tile_rect.left
            elif self.velocity.x < 0:
                rect.left = tile_rect.right
            self.x = rect.x
            self.velocity.x = 0

    def _move_vertically(self, delta_seconds: float, level: Level) -> None:
        """縦に動かし、床や天井のタイルにめり込んだら押し戻す。"""
        self.y += self.velocity.y * delta_seconds
        rect = self.hitbox
        for tile_rect in level.solid_rects_near(rect):
            if not rect.colliderect(tile_rect):
                continue
            # 落ちていてぶつかった → 床の上に乗せる。上昇中なら天井の下にくっつける
            if self.velocity.y > 0:
                rect.bottom = tile_rect.top
            elif self.velocity.y < 0:
                rect.top = tile_rect.bottom
            self.y = rect.y
            self.velocity.y = 0

    def _update_grounded(self, level: Level, delta_seconds: float) -> None:
        """地面に立っているかを調べ、空中にいる時間を数える。"""
        # 端数の丸めで 1 フレームだけ浮いたと判定されないよう、1 ピクセル下を調べる
        probe = self.hitbox.move(0, 1)
        # 上昇中ではなく、1 ピクセル下に足場があれば「立っている」
        self.on_ground = self.velocity.y >= 0 and any(
            probe.colliderect(tile_rect) for tile_rect in level.solid_rects_near(probe)
        )
        if self.on_ground:
            self._seconds_since_grounded = 0.0
        else:
            self._seconds_since_grounded += delta_seconds

    # --- 描画 ---

    def _current_frame(self) -> pygame.Surface:
        """今の状態（空中・走っている・止まっている）に合った絵を選ぶ。"""
        if not self.on_ground:
            return self.sprites.frame("jump", 0, self.facing_left)
        if abs(self.velocity.x) > RUN_ANIMATION_MIN_SPEED:
            # 経過時間からコマ番号を決める（10 コマ/秒なら 0.1 秒ごとに次の絵へ）
            frame_index = int(self._animation_seconds * settings.RUN_ANIMATION_FPS)
            return self.sprites.frame("run", frame_index, self.facing_left)
        return self.sprites.frame("idle", 0, self.facing_left)

    def draw(self, surface: pygame.Surface, camera_offset: pygame.Vector2) -> None:
        """プレイヤーの絵を画面に描く。カメラのずれの分だけ引いた位置に描く。"""
        image = self._current_frame()
        rect = self.hitbox
        # 絵の大きさが変わっても足元がずれないよう、足元の中央を合わせる
        draw_x = rect.centerx - image.get_width() // 2 - int(camera_offset.x)
        draw_y = rect.bottom - image.get_height() - int(camera_offset.y)
        # blit = 絵を別の絵の上に貼り付ける
        surface.blit(image, (draw_x, draw_y))
