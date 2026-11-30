"""AI が立てた行動の列を、1 つずつ PlayerIntent に変えて実行するコントローラー。

AI は「列 10 まで歩く → 高く跳ぶ → 1 秒待つ」のような行動の列をまとめて返す。
このコントローラーはそれを先頭から 1 つずつ取り出し、毎フレーム
「この行動を続けるにはどのキーを押せばよいか」を PlayerIntent にして返す。
行動が終わったら（目的地に着いた・着地した・時間が過ぎた）次の行動へ進む。
"""

from collections import deque
from collections.abc import Callable

from prompt_game import settings
from prompt_game.ai.plan import Action
from prompt_game.controllers.base import Controller
from prompt_game.intent import IDLE_INTENT, PlayerIntent, PlayerState

# 目標の列の中央にこれだけ近づいたら「着いた」とみなす（ピクセル）。止まるときの滑りを見込んで少し広めにする
ARRIVAL_TOLERANCE_PIXELS = 4.0
# 壁に当たって進めないときなどに、次の行動へ移るまでの余裕（秒）
MOVE_TIMEOUT_MARGIN_SECONDS = 1.5
# 地面にいないとき（前のジャンプの着地待ち）に、跳ぶのを待つ最大時間
JUMP_WAIT_FOR_GROUND_SECONDS = 1.5
# 跳んでから着地するまでの最大時間（高い所から落ちる場合も含む）
JUMP_TIMEOUT_SECONDS = 3.0
# 低いジャンプは、ボタンをこの時間だけ押して離す。すぐ離すと 1 段も上れないほど低くなるため
LOW_JUMP_HOLD_SECONDS = 0.05


class PlanController(Controller):
    def __init__(self, get_player_state: Callable[[], PlayerState]) -> None:
        # コントローラーはプレイヤー本体を触らず、読み取り専用の様子だけを見る
        self._get_player_state = get_player_state
        # これから実行する行動の待ち行列。deque は先頭から取り出すのが速いリスト
        self._queue: deque[Action] = deque()
        self._current: Action | None = None  # 今実行中の行動（なければ None）
        self._elapsed = 0.0  # 今の行動を始めてからの秒数
        self._jump_started = False  # ジャンプを始めたか
        self._left_ground = False  # ジャンプで地面を離れたか（着地の判定に使う）
        self._move_direction = 0  # move で進む向き（-1 = 左、1 = 右）
        self._move_timeout = 0.0  # move を諦めるまでの秒数

    @property
    def is_active(self) -> bool:
        """実行中か、まだ実行していない行動があれば True。"""
        return self._current is not None or bool(self._queue)

    @property
    def current_action(self) -> Action | None:
        return self._current

    def start(self, actions: list[Action]) -> None:
        """新しい計画に差し替える。実行中の計画は捨てる。"""
        self._queue = deque(actions)
        self._current = None

    def cancel(self) -> None:
        """計画を全部捨てて止まる。"""
        self._queue.clear()
        self._current = None

    def reset(self) -> None:
        self.cancel()

    def _begin(self, action: Action) -> None:
        """新しい行動を始める準備をする（経過時間などをリセットする）。"""
        self._current = action
        self._elapsed = 0.0
        self._jump_started = False
        self._left_ground = False
        if action.type == "move":
            state = self._get_player_state()
            # 目的地が今より右なら右（1）、左なら左（-1）へ進む
            distance = self._target_x(action) - state.feet_x
            self._move_direction = 1 if distance > 0 else -1
            # 普通に歩いてかかる時間 + 余裕。これを過ぎても着かなければ諦める（壁で止まった場合など）
            self._move_timeout = abs(distance) / settings.MOVE_SPEED + MOVE_TIMEOUT_MARGIN_SECONDS

    def _finish(self) -> None:
        self._current = None

    @staticmethod
    def _target_x(action: Action) -> float:
        """move の行き先の列を、その列の中央のピクセル位置に直す。"""
        return action.column * settings.TILE_SIZE + settings.TILE_SIZE / 2

    def get_intent(self, delta_seconds: float) -> PlayerIntent:
        """今の行動を 1 フレーム分進め、プレイヤーにさせることを返す。"""
        # 1 フレームで終わる行動（すでに目的地にいる move など）が続いても止まらないよう、ループで進める
        while True:
            if self._current is None:
                # 行動が残っていなければ止まる
                if not self._queue:
                    return IDLE_INTENT
                # 待ち行列の先頭を取り出して始める
                self._begin(self._queue.popleft())
            intent = self._step(self._current, delta_seconds)
            if intent is not None:
                self._elapsed += delta_seconds
                return intent
            # None が返った = この行動は終わったので、次の行動へ
            self._finish()

    def _step(self, action: Action, delta_seconds: float) -> PlayerIntent | None:
        """その行動を続けるなら PlayerIntent を、終わったなら None を返す。"""
        state = self._get_player_state()
        # 行動の種類ごとに、担当の関数へ振り分ける
        if action.type == "move":
            return self._step_move(action, state)
        if action.type == "jump":
            return self._step_jump(action, state)
        if action.type == "wait":
            # 指定の秒数が過ぎるまでは止まったまま、過ぎたら終わり
            return IDLE_INTENT if self._elapsed < action.seconds else None
        return None

    def _step_move(self, action: Action, state: PlayerState) -> PlayerIntent | None:
        """目的の列へ歩く。着いたら（または諦めたら）None を返す。"""
        remaining = self._target_x(action) - state.feet_x  # 目的地までの残り（右がプラス）
        arrived = abs(remaining) <= ARRIVAL_TOLERANCE_PIXELS
        # 勢いで目標を通り過ぎた場合も着いたことにする（行ったり来たりを防ぐ）
        passed = remaining * self._move_direction < 0
        if arrived or passed or self._elapsed > self._move_timeout:
            return None
        return PlayerIntent(move_x=self._move_direction)

    def _step_jump(self, action: Action, state: PlayerState) -> PlayerIntent | None:
        """跳んで、着地するまで指定の向きへ進む。着地したら None を返す。"""
        # --- まだ跳んでいないとき ---
        if not self._jump_started:
            if not state.on_ground:
                # 前のジャンプの着地を待つ。待ちすぎたら諦める
                return PlayerIntent(move_x=action.direction) if self._elapsed < JUMP_WAIT_FOR_GROUND_SECONDS else None
            # 地面にいるので跳ぶ（ジャンプボタンを押した状態を作る）
            self._jump_started = True
            self._elapsed = 0.0
            return PlayerIntent(move_x=action.direction, jump=True, jump_held=True)

        # --- 跳んだ後 ---
        # 一度地面を離れてから、また地面に立ったら「着地した」
        if not state.on_ground:
            self._left_ground = True
        elif self._left_ground:
            return None  # 着地した
        if self._elapsed > JUMP_TIMEOUT_SECONDS:
            return None

        # 高いジャンプはボタンを押し続ける。低いジャンプは少しだけ押してから離す
        jump_held = action.high or self._elapsed < LOW_JUMP_HOLD_SECONDS
        return PlayerIntent(move_x=action.direction, jump_held=jump_held)
