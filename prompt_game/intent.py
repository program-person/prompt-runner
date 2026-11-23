"""コントローラーからプレイヤーへ渡す「やりたいこと」。

キーボードでも AI でも、この形に変換して渡す。プレイヤーは誰が操作しているかを知らない。
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class PlayerIntent:
    move_x: int = 0  # -1 = 左、0 = 止まる、1 = 右
    jump: bool = False  # このフレームでジャンプを始めたい
    jump_held: bool = False  # ジャンプを押し続けている


IDLE_INTENT = PlayerIntent()
