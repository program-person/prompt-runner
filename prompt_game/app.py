"""ゲームループ。入力 → 更新 → 描画 を毎フレーム繰り返す。

このファイルがゲーム全体の司令塔。ステージ・プレイヤー・カメラ・AI などの部品を作り、
毎フレーム（1 秒に約 60 回）次の 3 つを順に行う。
  1. 入力：キーやウィンドウの操作を受け取る（handle_events）
  2. 更新：プレイヤーを動かし、コインやゴールの判定をする（update）
  3. 描画：画面を描き直す（draw）
"""

import os
from concurrent.futures import Future

# Windows で IME の変換候補ウィンドウを出すための SDL の設定。pygame を初期化する前に入れる必要がある
os.environ.setdefault("SDL_IME_SHOW_UI", "1")

import pygame

from prompt_game import settings
from prompt_game.ai.gemini_planner import GeminiPlanner, PlannerError
from prompt_game.ai.plan import describe, to_actions
from prompt_game.ai.situation import describe_situation
from prompt_game.background import Background
from prompt_game.camera import Camera
from prompt_game.controllers import Controller, KeyboardController, PlanController
from prompt_game.controllers.plan import LOW_JUMP_HOLD_SECONDS
from prompt_game.graphics import sprite_loader
from prompt_game.hud import Hud
from prompt_game.intent import IDLE_INTENT
from prompt_game.level import Level
from prompt_game.level_data import STAGE_1
from prompt_game.player import Player
from prompt_game.ui.prompt_box import PromptBox, StatusKind

# 足元がステージの下端からこれだけ下に落ちたらミスにする
FALL_OUT_MARGIN = 32
# 入力欄を開くキー（キーボードの Enter と、テンキーの Enter）
KEYS_OPEN_PROMPT = (pygame.K_RETURN, pygame.K_KP_ENTER)


class Game:
    """ゲーム全体をまとめるクラス。部品を持ち、毎フレームの処理を順に呼ぶ。"""

    def __init__(self, controller: Controller | None = None, planner=None, headless: bool = False) -> None:
        # pygame を使う準備をする
        pygame.init()
        # ウィンドウの大きさ = ゲーム画面の大きさ × 拡大率
        window_size = (settings.GAME_WIDTH * settings.WINDOW_SCALE, settings.GAME_HEIGHT * settings.WINDOW_SCALE)
        # headless=True（テスト用）のときはウィンドウを見えないようにして作る
        self.window = pygame.display.set_mode(window_size, pygame.HIDDEN if headless else 0)
        pygame.display.set_caption(settings.WINDOW_TITLE)
        # ゲームの絵はこの小さい画面に描いてから、ウィンドウへ拡大する
        self.canvas = pygame.Surface((settings.GAME_WIDTH, settings.GAME_HEIGHT))
        # フレームレートを一定に保つための時計
        self.clock = pygame.time.Clock()

        # --- ゲームの部品を作る ---
        self.level = Level(STAGE_1)  # ステージ（地面・コイン・ゴール）
        self.player = Player(sprite_loader.load_character(settings.PLAYER_CHARACTER), self.level.player_start)
        self.camera = Camera(self.level.pixel_width, self.level.pixel_height)  # プレイヤーを追うカメラ
        self.background = Background()  # 空・雲・山
        self.hud = Hud()  # コイン数などの文字表示
        self.prompt_box = PromptBox()  # AI への指示を打つ入力欄

        # 操作役は 2 つ。AI の計画があればそれに従い、なければ手動（キーボード）で動かす
        self.manual_controller = controller or KeyboardController()
        # やり直し（R）では変えない。遊び方の好みなので、オフにしたらオフのままにする
        self.keyboard_enabled = settings.KEYBOARD_CONTROL_ENABLED_AT_START
        # AI の計画を実行する操作役。プレイヤーの様子を知るために player.state（関数）を渡しておく
        self.plan_controller = PlanController(self.player.state)
        # テストでは本物の Gemini の代わりに偽物を渡せるようにしている
        self.planner = planner or GeminiPlanner()
        # AI に問い合わせ中の結果の受け取り口（Future）。問い合わせていないときは None
        self._pending_plan: Future | None = None

        self.running = True  # False になるとゲームループが終わる
        self._last_delta_seconds = 0.0  # 直前のフレームにかかった秒数
        self.restart()

    def restart(self) -> None:
        """ゲームを最初の状態に戻す（起動時と R キーで呼ばれる）。"""
        self.level.reset()  # コインを元に戻す
        self.manual_controller.reset()
        self.plan_controller.reset()  # 実行中の AI の計画を捨てる
        # 考え中の AI の返事は、届いても使わない
        self._pending_plan = None
        self.prompt_box.set_status("")
        self.prompt_box.set_instruction("")
        self.player.respawn(self.level.player_start)  # プレイヤーをスタート位置へ
        # カメラをなめらかに動かさず、一瞬でプレイヤーの位置に合わせる
        self.camera.snap_to(pygame.Vector2(self.player.hitbox.center))
        self.collected_coins = 0
        self.cleared = False
        self.elapsed_seconds = 0.0

    # --- AI ---

    def submit_instruction(self, instruction: str) -> None:
        """入力欄で送信された指示を、今の状況と一緒に AI へ送る。"""
        # 今のゲームの様子（位置・コインなど）を AI 向けの文章にする
        situation = describe_situation(self.level, self.player.state(), LOW_JUMP_HOLD_SECONDS)
        # 前の計画が動いていたら止める
        self.plan_controller.cancel()
        # 別スレッドで AI に問い合わせる。すぐに Future（あとで結果を受け取る引換券）が返り、ゲームは止まらない
        self._pending_plan = self.planner.request_plan_async(instruction, situation)
        self.prompt_box.set_instruction(instruction)
        self.prompt_box.set_status("AI：考え中…", StatusKind.THINKING)

    def _receive_plan(self) -> None:
        """AI の返事が届いていたら受け取り、計画の実行を始める。毎フレーム呼ばれる。"""
        future = self._pending_plan
        # 問い合わせていない、またはまだ返事が来ていないなら何もしない
        if future is None or not future.done():
            return
        self._pending_plan = None
        try:
            # 別スレッドの結果を取り出す。向こうで起きたエラーはここで投げ直される
            result = future.result()
        except PlannerError as error:
            self.prompt_box.set_status(str(error), StatusKind.ERROR)
            return
        except Exception as error:  # 想定外の失敗でもゲームは止めない
            self.prompt_box.set_status(f"AI の処理で予期しないエラー: {type(error).__name__}", StatusKind.ERROR)
            return

        # AI の返事を、ゲームで実行できる行動の列に直してから実行を始める
        actions = to_actions(result.plan, self.level.columns)
        self.plan_controller.start(actions)
        # 第一候補以外のモデルが答えたときは、切り替わったことが分かるようにモデル名を出す
        speaker = "AI" if result.model == self.planner.model else f"AI（{result.model}）"
        comment = f"{speaker}：{result.plan.comment}"
        # 行動があれば、AI のコメントの下に行動の要約（例：「列19へ 大ジャンプ→」）も出す
        self.prompt_box.set_status(f"{comment}\n{describe(actions)}" if actions else comment)

    # --- ループの中身 ---

    def handle_events(self) -> None:
        """たまったイベント（キー入力・ウィンドウ操作）を 1 つずつ処理する。"""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                # ウィンドウの × が押された
                self.running = False
            elif self.prompt_box.is_open:
                # 入力欄が開いている間のキーは、すべて入力欄に渡す
                instruction = self.prompt_box.handle_event(event)
                if instruction:
                    self.submit_instruction(instruction)
            elif event.type == pygame.KEYDOWN and event.key in KEYS_OPEN_PROMPT:
                self.prompt_box.open(self.window.get_size())
            elif event.type == pygame.KEYDOWN and event.key == settings.KEY_QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN and event.key == settings.KEY_RESTART:
                self.restart()
            elif event.type == pygame.KEYDOWN and event.key == settings.KEY_TOGGLE_KEYBOARD:
                self.toggle_keyboard()
            else:
                # それ以外（ジャンプキーなど）はキーボード操作役に渡す
                self.manual_controller.handle_event(event)

    def toggle_keyboard(self) -> None:
        """キーボードでの移動のオン・オフを切り替える（K キー）。"""
        self.keyboard_enabled = not self.keyboard_enabled
        # オフの間に押したジャンプが、オンにした瞬間に出ないようにする
        self.manual_controller.reset()

    def _choose_intent(self, delta_seconds: float):
        """このフレームでプレイヤーにさせること（PlayerIntent）を、どの操作役に従うか決めて返す。"""
        # 手動側には毎フレーム問い合わせる（押した瞬間の記録を次のフレームへ持ち越さないため）
        manual_intent = self.manual_controller.get_intent(delta_seconds)
        # 優先順位：クリア後は止まる → AI の計画があれば AI → 入力中・キー操作オフなら止まる → キーボード
        if self.cleared:
            return IDLE_INTENT
        if self.plan_controller.is_active:
            return self.plan_controller.get_intent(delta_seconds)
        if self.prompt_box.is_open or not self.keyboard_enabled:
            return IDLE_INTENT
        return manual_intent

    def update(self, delta_seconds: float) -> None:
        """ゲームの状態を 1 フレーム分進める（動かす・判定する）。"""
        self.elapsed_seconds += delta_seconds
        self._receive_plan()

        # 誰の操作に従うかを決めて、プレイヤーを動かす
        intent = self._choose_intent(delta_seconds)
        self.player.update(intent, delta_seconds, self.level)

        hitbox = self.player.hitbox
        # プレイヤーに触れたコインを取る
        self.collected_coins += self.level.collect_coins(hitbox)
        # ゴールの旗に触れたらクリア
        if not self.cleared and self.level.reached_goal(hitbox):
            self.cleared = True
            self.plan_controller.cancel()
        # 画面の下まで落ちたらミス
        if hitbox.top > self.level.pixel_height + FALL_OUT_MARGIN:
            # 落ちたらスタートに戻す。取ったコインはそのまま
            if self.plan_controller.is_active:
                self.plan_controller.cancel()
                self.prompt_box.set_status("穴に落ちたので、計画を中止しました", StatusKind.ERROR)
            self.player.respawn(self.level.player_start)
            self.camera.snap_to(pygame.Vector2(self.player.hitbox.center))

        # カメラをプレイヤーの方へ少しずつ動かす
        self.camera.update(pygame.Vector2(self.player.hitbox.center), delta_seconds)

    def draw(self) -> None:
        """画面を描き直す。奥にあるもの（背景）から順に重ねて描く。"""
        # カメラがどれだけずれているか。これを引いて描くと、画面がスクロールして見える
        offset = self.camera.offset
        self.background.draw(self.canvas, offset)
        self.level.draw(self.canvas, offset, self.elapsed_seconds)
        self.player.draw(self.canvas, offset)
        self.hud.draw(
            self.canvas, self.collected_coins, self.level.total_coins, self.elapsed_seconds, self.cleared, self.keyboard_enabled
        )

        # 小さい画面（canvas）をウィンドウの大きさに引き伸ばして写す
        pygame.transform.scale(self.canvas, self.window.get_size(), self.window)
        # 日本語の文字はにじまないよう、拡大した後のウィンドウに直接描く
        self.prompt_box.draw(self.window, self._last_delta_seconds, self.keyboard_enabled)
        # 描いた内容を実際の画面に表示する
        pygame.display.flip()

    def step(self, delta_seconds: float) -> None:
        """1 フレーム分進める。テストからも呼べるように分けている。"""
        # 1 フレームが長すぎると壁をすり抜けるので、上限で切る
        self._last_delta_seconds = min(delta_seconds, settings.MAX_FRAME_SECONDS)
        self.handle_events()
        self.update(self._last_delta_seconds)
        self.draw()

    def run(self) -> None:
        """ゲームループ。running が False になるまで step を繰り返す。"""
        try:
            while self.running:
                # tick は前のフレームからの経過時間をミリ秒で返す。1000 で割って秒にする
                delta_seconds = self.clock.tick(settings.TARGET_FPS) / 1000
                self.step(delta_seconds)
        finally:
            # エラーで止まった場合も含め、終わるときは必ず後片付けをする
            self.planner.shutdown()
            pygame.quit()
