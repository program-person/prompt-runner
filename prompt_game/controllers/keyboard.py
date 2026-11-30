"""キーボードで操作するコントローラー。"""

import pygame

from prompt_game import settings
from prompt_game.controllers.base import Controller
from prompt_game.intent import PlayerIntent


class KeyboardController(Controller):
    def __init__(self) -> None:
        # 「押した瞬間」はイベントでしか取れないので、次の get_intent まで覚えておく
        self._jump_pressed = False

    def handle_event(self, event: pygame.event.Event) -> None:
        """ジャンプキーが押された瞬間を記録する。"""
        if event.type == pygame.KEYDOWN and event.key in settings.KEYS_JUMP:
            self._jump_pressed = True

    def get_intent(self, delta_seconds: float) -> PlayerIntent:
        """今押されているキーから、このフレームの PlayerIntent を作る。"""
        # 今押されているキーの一覧（押されていれば True）
        pressed = pygame.key.get_pressed()
        left = any(pressed[key] for key in settings.KEYS_LEFT)
        right = any(pressed[key] for key in settings.KEYS_RIGHT)
        # True は 1、False は 0 として計算できる。右だけ → 1、左だけ → -1、両方か無し → 0
        move_x = int(right) - int(left)
        jump_held = any(pressed[key] for key in settings.KEYS_JUMP)

        intent = PlayerIntent(move_x=move_x, jump=self._jump_pressed, jump_held=jump_held)
        # 「押した瞬間」は 1 回だけ伝えればよいので、伝えたら消す
        self._jump_pressed = False
        return intent

    def reset(self) -> None:
        self._jump_pressed = False
