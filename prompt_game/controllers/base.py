"""コントローラーの共通の形。AI で動かすときは、これを継承したクラスを作る。"""

from abc import ABC, abstractmethod

import pygame

from prompt_game.intent import PlayerIntent


class Controller(ABC):
    def handle_event(self, event: pygame.event.Event) -> None:
        """pygame のイベントを受け取る。使わないコントローラーは何もしなくてよい。"""

    @abstractmethod
    def get_intent(self, delta_seconds: float) -> PlayerIntent:
        """このフレームでプレイヤーにさせたいことを返す。毎フレーム 1 回呼ばれる。"""

    def reset(self) -> None:
        """リスタート時に呼ばれる。内部状態を持つコントローラーはここで消す。"""
