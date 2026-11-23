"""ゲームループ。入力 → 更新 → 描画 を毎フレーム繰り返す。"""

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
KEYS_OPEN_PROMPT = (pygame.K_RETURN, pygame.K_KP_ENTER)


class Game:
    def __init__(self, controller: Controller | None = None, planner=None, headless: bool = False) -> None:
        pygame.init()
        window_size = (settings.GAME_WIDTH * settings.WINDOW_SCALE, settings.GAME_HEIGHT * settings.WINDOW_SCALE)
        self.window = pygame.display.set_mode(window_size, pygame.HIDDEN if headless else 0)
        pygame.display.set_caption(settings.WINDOW_TITLE)
        # ゲームの絵はこの小さい画面に描いてから、ウィンドウへ拡大する
        self.canvas = pygame.Surface((settings.GAME_WIDTH, settings.GAME_HEIGHT))
        self.clock = pygame.time.Clock()

        self.level = Level(STAGE_1)
        self.player = Player(sprite_loader.load_character(settings.PLAYER_CHARACTER), self.level.player_start)
        self.camera = Camera(self.level.pixel_width, self.level.pixel_height)
        self.background = Background()
        self.hud = Hud()
        self.prompt_box = PromptBox()

        # 操作役は 2 つ。AI の計画があればそれに従い、なければ手動（キーボード）で動かす
        self.manual_controller = controller or KeyboardController()
        # やり直し（R）では変えない。遊び方の好みなので、オフにしたらオフのままにする
        self.keyboard_enabled = settings.KEYBOARD_CONTROL_ENABLED_AT_START
        self.plan_controller = PlanController(self.player.state)
        # テストでは本物の Gemini の代わりに偽物を渡せるようにしている
        self.planner = planner or GeminiPlanner()
        self._pending_plan: Future | None = None

        self.running = True
        self._last_delta_seconds = 0.0
        self.restart()

    def restart(self) -> None:
        self.level.reset()
        self.manual_controller.reset()
        self.plan_controller.reset()
        # 考え中の AI の返事は、届いても使わない
        self._pending_plan = None
        self.prompt_box.set_status("")
        self.prompt_box.set_instruction("")
        self.player.respawn(self.level.player_start)
        self.camera.snap_to(pygame.Vector2(self.player.hitbox.center))
        self.collected_coins = 0
        self.cleared = False
        self.elapsed_seconds = 0.0

    # --- AI ---

    def submit_instruction(self, instruction: str) -> None:
        situation = describe_situation(self.level, self.player.state(), LOW_JUMP_HOLD_SECONDS)
        self.plan_controller.cancel()
        self._pending_plan = self.planner.request_plan_async(instruction, situation)
        self.prompt_box.set_instruction(instruction)
        self.prompt_box.set_status("AI：考え中…", StatusKind.THINKING)

    def _receive_plan(self) -> None:
        future = self._pending_plan
        if future is None or not future.done():
            return
        self._pending_plan = None
        try:
            result = future.result()
        except PlannerError as error:
            self.prompt_box.set_status(str(error), StatusKind.ERROR)
            return
        except Exception as error:  # 想定外の失敗でもゲームは止めない
            self.prompt_box.set_status(f"AI の処理で予期しないエラー: {type(error).__name__}", StatusKind.ERROR)
            return

        actions = to_actions(result.plan, self.level.columns)
        self.plan_controller.start(actions)
        # 第一候補以外のモデルが答えたときは、切り替わったことが分かるようにモデル名を出す
        speaker = "AI" if result.model == self.planner.model else f"AI（{result.model}）"
        comment = f"{speaker}：{result.plan.comment}"
        self.prompt_box.set_status(f"{comment}\n{describe(actions)}" if actions else comment)

    # --- ループの中身 ---

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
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
                self.manual_controller.handle_event(event)

    def toggle_keyboard(self) -> None:
        self.keyboard_enabled = not self.keyboard_enabled
        # オフの間に押したジャンプが、オンにした瞬間に出ないようにする
        self.manual_controller.reset()

    def _choose_intent(self, delta_seconds: float):
        # 手動側には毎フレーム問い合わせる（押した瞬間の記録を次のフレームへ持ち越さないため）
        manual_intent = self.manual_controller.get_intent(delta_seconds)
        if self.cleared:
            return IDLE_INTENT
        if self.plan_controller.is_active:
            return self.plan_controller.get_intent(delta_seconds)
        if self.prompt_box.is_open or not self.keyboard_enabled:
            return IDLE_INTENT
        return manual_intent

    def update(self, delta_seconds: float) -> None:
        self.elapsed_seconds += delta_seconds
        self._receive_plan()

        intent = self._choose_intent(delta_seconds)
        self.player.update(intent, delta_seconds, self.level)

        hitbox = self.player.hitbox
        self.collected_coins += self.level.collect_coins(hitbox)
        if not self.cleared and self.level.reached_goal(hitbox):
            self.cleared = True
            self.plan_controller.cancel()
        if hitbox.top > self.level.pixel_height + FALL_OUT_MARGIN:
            # 落ちたらスタートに戻す。取ったコインはそのまま
            if self.plan_controller.is_active:
                self.plan_controller.cancel()
                self.prompt_box.set_status("穴に落ちたので、計画を中止しました", StatusKind.ERROR)
            self.player.respawn(self.level.player_start)
            self.camera.snap_to(pygame.Vector2(self.player.hitbox.center))

        self.camera.update(pygame.Vector2(self.player.hitbox.center), delta_seconds)

    def draw(self) -> None:
        offset = self.camera.offset
        self.background.draw(self.canvas, offset)
        self.level.draw(self.canvas, offset, self.elapsed_seconds)
        self.player.draw(self.canvas, offset)
        self.hud.draw(
            self.canvas, self.collected_coins, self.level.total_coins, self.elapsed_seconds, self.cleared, self.keyboard_enabled
        )

        pygame.transform.scale(self.canvas, self.window.get_size(), self.window)
        # 日本語の文字はにじまないよう、拡大した後のウィンドウに直接描く
        self.prompt_box.draw(self.window, self._last_delta_seconds, self.keyboard_enabled)
        pygame.display.flip()

    def step(self, delta_seconds: float) -> None:
        """1 フレーム分進める。テストからも呼べるように分けている。"""
        self._last_delta_seconds = min(delta_seconds, settings.MAX_FRAME_SECONDS)
        self.handle_events()
        self.update(self._last_delta_seconds)
        self.draw()

    def run(self) -> None:
        try:
            while self.running:
                delta_seconds = self.clock.tick(settings.TARGET_FPS) / 1000
                self.step(delta_seconds)
        finally:
            self.planner.shutdown()
            pygame.quit()
