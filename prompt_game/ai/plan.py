"""AI が返す「行動の列」の形と、それをゲームで安全に使える値に直す処理。

移動先は「ステージの何列目か」で指定させる。相対距離（何タイル進む）だと、
ジャンプでどこに着地したかを AI が足し算し続ける必要があり、ずれが積み重なるため。

流れ：Gemini が JSON で返す → AiPlan（Pydantic）で読み取る → to_actions で Action の列に直す
"""

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, Field

# AI の値をそのまま信じず、この範囲に収める
MAX_ACTIONS = 20
MAX_WAIT_SECONDS = 5.0

# Literal：決まった文字列のどれかしか入らない型
ActionType = Literal["move", "jump", "wait"]
Direction = Literal["left", "right", "none"]


# --- Gemini に渡すスキーマ ---
# 任意項目が多いと構造化出力の分岐が増えるので、すべて必須にして「使わないときは 0 / false / none」とする
# Pydantic の BaseModel を継承すると、JSON の読み取りと型のチェックを自動でしてくれる。
# また、このクラスから「返してほしい JSON の形（スキーマ）」を作って Gemini に渡せる。
# Field の description は、Gemini に各項目の意味を伝える説明文になる


class AiAction(BaseModel):
    type: ActionType = Field(description="move=指定した列まで歩く, jump=跳ぶ, wait=待つ")
    column: int = Field(description="move の行き先（ステージの左端から何列目か）。move 以外は 0")
    direction: Direction = Field(description="jump で跳ぶ向き。真上に跳ぶときと move・wait のときは none")
    high: bool = Field(description="jump のとき true なら高く、false なら低く跳ぶ。jump 以外は false")
    seconds: float = Field(description="wait で待つ秒数。wait 以外は 0")


class AiPlan(BaseModel):
    comment: str = Field(description="プレイヤーへの短い返事（日本語、40 文字以内）")
    actions: list[AiAction] = Field(description="上から順に実行する行動の列（最大 20 個）")


# --- ゲームが実行する形 ---


@dataclass(frozen=True)
class Action:
    """PlanController が実行する 1 つの行動。値は範囲に収めた後のもの。"""

    type: ActionType
    column: int = 0
    direction: int = 0  # -1 = 左、0 = なし、1 = 右
    high: bool = False
    seconds: float = 0.0


# AI の向きの文字列 → ゲームで使う数値
_DIRECTION_TO_SIGN = {"left": -1, "right": 1, "none": 0}


def to_actions(plan: AiPlan, level_columns: int) -> list[Action]:
    """AI の計画を実行できる行動に直す。範囲外の値は収め、意味のない行動は捨てる。"""
    actions: list[Action] = []
    # [:MAX_ACTIONS] で先頭の 20 個だけ使う
    for ai_action in plan.actions[:MAX_ACTIONS]:
        if ai_action.type == "move":
            # 列を 0〜（ステージの右端）の範囲に収める
            column = max(0, min(level_columns - 1, ai_action.column))
            actions.append(Action("move", column=column))
        elif ai_action.type == "jump":
            actions.append(Action("jump", direction=_DIRECTION_TO_SIGN[ai_action.direction], high=ai_action.high))
        elif ai_action.type == "wait":
            # 待つ時間を 0〜5 秒に収める。0 秒なら待つ意味がないので捨てる
            seconds = max(0.0, min(MAX_WAIT_SECONDS, ai_action.seconds))
            if seconds > 0:
                actions.append(Action("wait", seconds=seconds))
    return actions


def describe(actions: list[Action]) -> str:
    """画面に出す短い説明（例：「列19へ 大ジャンプ→ 列30へ」）。"""
    arrows = {-1: "←", 0: "↑", 1: "→"}
    parts = []
    for action in actions:
        if action.type == "move":
            parts.append(f"列{action.column}へ")
        elif action.type == "jump":
            parts.append(("大ジャンプ" if action.high else "小ジャンプ") + arrows[action.direction])
        else:
            # :g は「1.0 → 1」のように、余計な 0 を付けずに数を書く書式
            parts.append(f"{action.seconds:g}秒待つ")
    return " ".join(parts)
