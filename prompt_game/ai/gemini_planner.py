"""Gemini に指示と状況を渡して、行動の列（AiPlan）を返してもらう。

API の呼び出しは数秒かかるので、別スレッドで実行してゲームループを止めない。
利用制限はモデルごとに数えられるので、制限に当たったら次のモデルに切り替えて呼び直す。

流れ：
  1. ゲームが request_plan_async を呼ぶ → 別スレッドで request_plan が動き始める
  2. request_plan は、使えるモデルを順に試して Gemini に「指示 + 状況」を送る
  3. 返ってきた JSON を AiPlan として読み取り、PlanResult にして返す
  4. 失敗したら、画面に出せる日本語のメッセージを付けて PlannerError を投げる
"""

import os
import time
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from pydantic import ValidationError

from prompt_game.ai.plan import AiPlan

# .env ファイルの場所。このファイル（prompt_game/ai/gemini_planner.py）から 2 つ上のフォルダ = リポジトリの直下
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
# .env（環境変数）に書く項目の名前
API_KEY_ENV = "GEMINI_API_KEY"
MODEL_ENV = "GEMINI_MODEL"
FALLBACK_MODELS_ENV = "GEMINI_FALLBACK_MODELS"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
# 無料枠があるモデルを、速い順に並べたもの（2026-11 の料金表で確認）
DEFAULT_FALLBACK_MODELS = [
    "gemini-3.1-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.8-flash",
    "gemini-4-hydrogen",
]
# これ以上待っても返事が来なければ諦める（秒）
REQUEST_TIMEOUT_SECONDS = 30.0

# 失敗したモデルを、しばらく候補から外しておく時間（秒）
RATE_LIMIT_COOLDOWN_SECONDS = 60.0
SERVER_ERROR_COOLDOWN_SECONDS = 15.0
# モデルが見つからない・使えない（404）は、起動し直すまで外す
UNAVAILABLE_COOLDOWN_SECONDS = float("inf")

# AI に毎回渡す「役割とルールの説明」（システム指示）。プレイヤーの指示とは別に渡す
SYSTEM_INSTRUCTION = """\
あなたは横スクロールアクションゲームのキャラクターを動かす AI です。
プレイヤー（人間）が日本語で出した指示と、ゲームの状況を読んで、キャラクターの行動の列を JSON で返します。

# 行動
- move: column で指定した列まで歩く（列番号はステージの左端から数えた絶対位置）
- jump: その場で跳び、着地するまで direction の向きへ進み続ける。high=true で高く、false で低く跳ぶ
- wait: seconds 秒止まる
- 使わない項目は column=0, direction="none", high=false, seconds=0 にする

# 知らされること・知らされないこと
- 知らされるのは、今いる列、近くのコインの位置、体の性能だけ
- 穴・段差・浮いた足場・ゴールの位置は知らされない。プレイヤーの指示の言葉を手がかりに動く

# 動かし方のコツ
- 「N マス（N 歩）右へ」は、今いる列 + N を column に指定する。左なら今いる列 - N
- 「少し」「ちょっと」は 2〜3 列、「たくさん」「ずっと」は 10 列くらいを目安にする
- 「跳んで」「ジャンプ」は jump。向きの指示がなければ direction="none"（真上）
- 「穴を越えて」「段差に乗って」「高く跳んで」は high=true。「軽く」「小さく」跳ぶなら high=false
- 「走りながら跳んで」「跳び越えて」は、直前の move と同じ向きを jump の direction にする
- コインの高さが 1 なら、その列を歩いて通るだけで取れる。2 以上ならその列の下で真上か進む向きに跳ぶ
- 着地した位置は少しずれることがある。ジャンプの後の move は、次に行きたい列を指定すればよい
- 指示の最後までやり切る。「〜して、その先まで進んで」なら、跳んだ後も move で続きを進める

# 返事
- comment は日本語で 40 文字以内。何をするかを短く言う
- 指示がゲームの操作と関係ないとき、またはできないときは actions を空にして、comment で理由を言う
"""


class PlannerError(Exception):
    """画面にそのまま出せる日本語のエラー。"""


@dataclass(frozen=True)
class PlanResult:
    """AI から受け取った計画と、どのモデルが答えたか。"""

    plan: AiPlan
    model: str  # 実際に答えたモデル（切り替えが起きたかを画面に出すため）


def _parse_model_list(text: str) -> list[str]:
    """ "a, b,,c" のようなカンマ区切りの文字列を ["a", "b", "c"] にする（空の項目は捨てる）。"""
    return [name.strip() for name in text.split(",") if name.strip()]


def _status_code(error: Exception) -> int | None:
    """エラーから HTTP の状態コード（429 や 404 など）を取り出す。なければ None。"""
    # getattr(物, 名前, None) は「その属性があれば値を、なければ None を返す」
    status = getattr(error, "status_code", None) or getattr(error, "code", None)
    return status if isinstance(status, int) else None


def _cooldown_for(error: Exception) -> float | None:
    """別のモデルで呼び直す価値があるエラーなら、そのモデルを外す時間を返す。そうでなければ None。"""
    status = _status_code(error)
    if status == 429:
        return RATE_LIMIT_COOLDOWN_SECONDS
    if status == 404:
        return UNAVAILABLE_COOLDOWN_SECONDS
    if status is not None and status >= 500:
        return SERVER_ERROR_COOLDOWN_SECONDS
    if "Timeout" in type(error).__name__:
        return SERVER_ERROR_COOLDOWN_SECONDS
    # キーの間違い（401/403）や通信できない状態は、モデルを変えても直らない
    return None


class GeminiPlanner:
    """Gemini に計画を問い合わせる係。モデルの切り替えと別スレッドでの実行も受け持つ。"""

    def __init__(self, client=None) -> None:
        # .env の中身を環境変数として読み込む
        # 既に環境変数がある場合はそちらを優先する（override=False）
        load_dotenv(ENV_FILE, override=False)
        primary = os.environ.get(MODEL_ENV, "").strip() or DEFAULT_MODEL
        fallbacks = _parse_model_list(os.environ.get(FALLBACK_MODELS_ENV, "")) or DEFAULT_FALLBACK_MODELS
        # 先頭が第一候補。同じモデルが二度入らないようにする
        # （dict.fromkeys は順番を保ったまま重複を取り除く小技）
        self.models = list(dict.fromkeys([primary, *fallbacks]))
        # テストでは偽のクライアントを渡せる
        self._client = client
        # モデル名 → この時刻（time.monotonic）まで候補から外す
        self._cooldown_until: dict[str, float] = {}
        # 裏で仕事をするスレッドを 1 本だけ用意する。ここに頼んだ処理はゲームループと並行して動く
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="gemini")

    @property
    def model(self) -> str:
        """第一候補のモデル名。"""
        return self.models[0]

    def _get_client(self):
        """Gemini と通信するクライアントを返す。初めて呼ばれたときに作る。"""
        if self._client is not None:
            return self._client
        api_key = os.environ.get(API_KEY_ENV, "").strip()
        if not api_key:
            raise PlannerError(f".env の {API_KEY_ENV} が空です。API キーを書いてから起動し直してください")
        # import が重いので、初めて使うときに読み込む
        from google import genai

        self._client = genai.Client(api_key=api_key)
        return self._client

    def _candidate_models(self) -> list[str]:
        """今回試すモデルを、試す順に返す。休み中のモデルは後回しか除外する。"""
        # time.monotonic() は「ある時点からの秒数」。時計を合わせ直しても戻らないので、時間の差を測るのに使う
        now = time.monotonic()
        available = [model for model in self.models if self._cooldown_until.get(model, 0.0) <= now]
        if available:
            return available
        # 全部が休み中なら、使えなくなったもの（404）以外を早く復帰する順に試す
        retryable = [model for model in self.models if self._cooldown_until[model] != UNAVAILABLE_COOLDOWN_SECONDS]
        return sorted(retryable, key=lambda model: self._cooldown_until[model])

    def request_plan(self, instruction: str, situation: str) -> PlanResult:
        """指示と状況から計画をもらう（呼び出し元のスレッドで待つ）。"""
        client = self._get_client()
        user_input = f"# プレイヤーの指示\n{instruction}\n\n# ゲームの状況\n{situation}"

        candidates = self._candidate_models()
        if not candidates:
            raise PlannerError(f"使えるモデルがありません。.env の {MODEL_ENV} / {FALLBACK_MODELS_ENV} を確認してください")

        last_error: Exception | None = None
        # 候補のモデルを順に試し、最初に答えてくれたモデルの返事を使う
        for model in candidates:
            try:
                # Gemini に送る。response_format で「AiPlan の形の JSON で返して」と指定している
                interaction = client.interactions.create(
                    model=model,
                    input=user_input,
                    system_instruction=SYSTEM_INSTRUCTION,
                    response_format={
                        "type": "text",
                        "mime_type": "application/json",
                        "schema": AiPlan.model_json_schema(),
                    },
                    timeout=REQUEST_TIMEOUT_SECONDS,
                )
            except Exception as error:  # SDK の例外の種類が多いので、状態コードで見分ける
                cooldown = _cooldown_for(error)
                if cooldown is None:
                    raise PlannerError(_explain_api_error(error)) from error
                # このモデルはしばらく休ませて、次のモデルを試す
                self._cooldown_until[model] = time.monotonic() + cooldown
                last_error = error
                continue

            try:
                # 返ってきた JSON の文字列を AiPlan に読み取る。形が違えば ValidationError になる
                return PlanResult(AiPlan.model_validate_json(interaction.output_text or ""), model)
            except ValidationError as error:
                raise PlannerError("AI の返事を読み取れませんでした。もう一度試してください") from error

        # ここに来るのは、全部のモデルが失敗したとき
        assert last_error is not None
        raise PlannerError("どのモデルも使えませんでした。" + _explain_api_error(last_error)) from last_error

    def request_plan_async(self, instruction: str, situation: str) -> Future:
        """別スレッドで request_plan を実行する。結果（PlanResult）は Future から受け取る。

        Future は「あとで結果を受け取れる引換券」。done() で終わったかを確かめ、result() で結果を取り出す。
        """
        return self._executor.submit(self.request_plan, instruction, situation)

    def shutdown(self) -> None:
        """ゲーム終了時に、裏のスレッドを片付ける。"""
        # 通信中のリクエストは待たずに終わる（ゲームの終了を遅らせないため）
        self._executor.shutdown(wait=False, cancel_futures=True)


def _explain_api_error(error: Exception) -> str:
    """API のエラーを、画面に出す日本語の説明に直す。"""
    status = _status_code(error)
    if status == 400:
        return "リクエストが拒否されました（400）"
    if status in (401, 403):
        return f"API キーが使えません（{status}）。.env の {API_KEY_ENV} を確認してください"
    if status == 404:
        return f"モデルが見つかりません（404）。.env の {MODEL_ENV} を確認してください"
    if status == 429:
        return "回数制限に達しました（429）。少し待ってから試してください"
    if status is not None and status >= 500:
        return f"Gemini 側のエラーです（{status}）。少し待ってから試してください"
    name = type(error).__name__
    if "Timeout" in name:
        return "AI の返事が時間内に来ませんでした"
    if "Connection" in name:
        return "Gemini に接続できません。ネット接続を確認してください"
    return f"AI の呼び出しに失敗しました（{name}）"
