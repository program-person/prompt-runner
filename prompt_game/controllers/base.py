"""コントローラーの共通の形。AI で動かすときは、これを継承したクラスを作る。

コントローラー（操作役）は「プレイヤーに何をさせたいか」を決める係。
キーボード版も AI 版も同じ形（同じメソッド名）にしておくと、ゲーム側はどちらか気にせず使える。
"""

from abc import ABC, abstractmethod

import pygame

from prompt_game.intent import PlayerIntent


# ABC（抽象基底クラス）：このクラスそのものは使わず、「この形で作ってね」という型紙として使う
class Controller(ABC):
    def handle_event(self, event: pygame.event.Event) -> None:
        """pygame のイベントを受け取る。使わないコントローラーは何もしなくてよい。"""

    # @abstractmethod：継承したクラスで必ず中身を書かないといけないメソッドの印
    @abstractmethod
    def get_intent(self, delta_seconds: float) -> PlayerIntent:
        """このフレームでプレイヤーにさせたいことを返す。毎フレーム 1 回呼ばれる。"""

    def reset(self) -> None:
        """リスタート時に呼ばれる。内部状態を持つコントローラーはここで消す。"""
