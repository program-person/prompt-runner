"""画面上の文字（コイン数・クリア表示・操作説明）。

HUD（ヘッドアップディスプレイ）は、ゲーム画面の上に重ねて出す情報表示のこと。
"""

import pygame

from prompt_game import settings

TEXT_COLOR = (255, 255, 255)
SHADOW_COLOR = (34, 32, 52)
SMALL_FONT_SIZE = 12
LARGE_FONT_SIZE = 28
MARGIN = 6
HINT_SECONDS = 6.0  # 操作説明を出しておく時間


class Hud:
    def __init__(self) -> None:
        # 標準フォントは日本語を持たないので、表示は英語にしている
        # Font(None, 大きさ) で pygame に入っている標準フォントを使う
        self._small_font = pygame.font.Font(None, SMALL_FONT_SIZE)
        self._large_font = pygame.font.Font(None, LARGE_FONT_SIZE)

    def _draw_text(self, surface: pygame.Surface, font: pygame.font.Font, text: str, position: tuple[int, int], centered: bool = False) -> None:
        """影付きの文字を描く。centered=True なら position が文字の中心になる。"""
        # ドットをはっきり見せるため、アンチエイリアスは切る
        # render で文字を絵（Surface）にする。影用と本体用の 2 枚を作る
        shadow = font.render(text, False, SHADOW_COLOR)
        label = font.render(text, False, TEXT_COLOR)
        x, y = position
        if centered:
            x -= label.get_width() // 2
            y -= label.get_height() // 2
        # 影を右下に 1 ピクセルずらして先に描き、その上に本体を描く（背景が明るくても読みやすい）
        surface.blit(shadow, (x + 1, y + 1))
        surface.blit(label, (x, y))

    def draw(
        self,
        surface: pygame.Surface,
        collected_coins: int,
        total_coins: int,
        elapsed_seconds: float,
        cleared: bool,
        keyboard_enabled: bool,
    ) -> None:
        """コイン数、最初の数秒だけ操作説明、クリアしたら GOAL! を描く。"""
        self._draw_text(surface, self._small_font, f"COIN {collected_coins}/{total_coins}", (MARGIN, MARGIN))

        if elapsed_seconds < HINT_SECONDS and not cleared:
            # キー操作がオフのときは、移動の説明を出さない
            hint = "MOVE: <- ->  JUMP: SPACE  RESTART: R" if keyboard_enabled else "RESTART: R"
            # 画面下は AI の入力欄と返事を出す場所なので、操作説明はコイン数の下に置く
            self._draw_text(surface, self._small_font, hint, (MARGIN, MARGIN + SMALL_FONT_SIZE))

        if cleared:
            center_x = settings.GAME_WIDTH // 2
            center_y = settings.GAME_HEIGHT // 2
            self._draw_text(surface, self._large_font, "GOAL!", (center_x, center_y - 10), centered=True)
            self._draw_text(surface, self._small_font, "PRESS R TO RESTART", (center_x, center_y + 12), centered=True)
