"""コントローラーとプレイヤーの間で受け渡すデータ。

キーボードでも AI でも、PlayerIntent に変換して渡す。プレイヤーは誰が操作しているかを知らない。
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class PlayerIntent:
    move_x: int = 0  # -1 = 左、0 = 止まる、1 = 右
    jump: bool = False  # このフレームでジャンプを始めたい
    jump_held: bool = False  # ジャンプを押し続けている


IDLE_INTENT = PlayerIntent()


@dataclass(frozen=True)
class PlayerState:
    """コントローラーが判断に使うプレイヤーの様子（読み取り専用）。"""

    feet_x: float  # 足元の中央（ピクセル）
    feet_y: float
    on_ground: bool
