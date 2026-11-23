"""AI が立てた行動の列を、1 つずつ PlayerIntent に変えて実行するコントローラー。"""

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
        self._queue: deque[Action] = deque()
        self._current: Action | None = None
        self._elapsed = 0.0
        self._jump_started = False
        self._left_ground = False
        self._move_direction = 0
        self._move_timeout = 0.0

    @property
    def is_active(self) -> bool:
        return self._current is not None or bool(self._queue)

    @property
    def current_action(self) -> Action | None:
        return self._current

    def start(self, actions: list[Action]) -> None:
        """新しい計画に差し替える。実行中の計画は捨てる。"""
        self._queue = deque(actions)
        self._current = None

    def cancel(self) -> None:
        self._queue.clear()
        self._current = None

    def reset(self) -> None:
        self.cancel()

    def _begin(self, action: Action) -> None:
        self._current = action
        self._elapsed = 0.0
        self._jump_started = False
        self._left_ground = False
        if action.type == "move":
            state = self._get_player_state()
            distance = self._target_x(action) - state.feet_x
            self._move_direction = 1 if distance > 0 else -1
            self._move_timeout = abs(distance) / settings.MOVE_SPEED + MOVE_TIMEOUT_MARGIN_SECONDS

    def _finish(self) -> None:
        self._current = None

    @staticmethod
    def _target_x(action: Action) -> float:
        return action.column * settings.TILE_SIZE + settings.TILE_SIZE / 2

    def get_intent(self, delta_seconds: float) -> PlayerIntent:
        # 1 フレームで終わる行動（すでに目的地にいる move など）が続いても止まらないよう、ループで進める
        while True:
            if self._current is None:
                if not self._queue:
                    return IDLE_INTENT
                self._begin(self._queue.popleft())
            intent = self._step(self._current, delta_seconds)
            if intent is not None:
                self._elapsed += delta_seconds
                return intent
            self._finish()

    def _step(self, action: Action, delta_seconds: float) -> PlayerIntent | None:
        """その行動を続けるなら PlayerIntent を、終わったなら None を返す。"""
        state = self._get_player_state()
        if action.type == "move":
            return self._step_move(action, state)
        if action.type == "jump":
            return self._step_jump(action, state)
        if action.type == "wait":
            return IDLE_INTENT if self._elapsed < action.seconds else None
        return None

    def _step_move(self, action: Action, state: PlayerState) -> PlayerIntent | None:
        remaining = self._target_x(action) - state.feet_x
        arrived = abs(remaining) <= ARRIVAL_TOLERANCE_PIXELS
        # 勢いで目標を通り過ぎた場合も着いたことにする（行ったり来たりを防ぐ）
        passed = remaining * self._move_direction < 0
        if arrived or passed or self._elapsed > self._move_timeout:
            return None
        return PlayerIntent(move_x=self._move_direction)

    def _step_jump(self, action: Action, state: PlayerState) -> PlayerIntent | None:
        if not self._jump_started:
            if not state.on_ground:
                # 前のジャンプの着地を待つ。待ちすぎたら諦める
                return PlayerIntent(move_x=action.direction) if self._elapsed < JUMP_WAIT_FOR_GROUND_SECONDS else None
            self._jump_started = True
            self._elapsed = 0.0
            return PlayerIntent(move_x=action.direction, jump=True, jump_held=True)

        if not state.on_ground:
            self._left_ground = True
        elif self._left_ground:
            return None  # 着地した
        if self._elapsed > JUMP_TIMEOUT_SECONDS:
            return None

        jump_held = action.high or self._elapsed < LOW_JUMP_HOLD_SECONDS
        return PlayerIntent(move_x=action.direction, jump_held=jump_held)
