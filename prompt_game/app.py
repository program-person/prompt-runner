"""ゲームループ。入力 → 更新 → 描画 を毎フレーム繰り返す。"""

import pygame

from prompt_game import settings
from prompt_game.background import Background
from prompt_game.camera import Camera
from prompt_game.controllers import Controller, KeyboardController
from prompt_game.graphics import sprite_loader
from prompt_game.hud import Hud
from prompt_game.intent import IDLE_INTENT
from prompt_game.level import Level
from prompt_game.level_data import STAGE_1
from prompt_game.player import Player

# 足元がステージの下端からこれだけ下に落ちたらミスにする
FALL_OUT_MARGIN = 32


class Game:
    def __init__(self, controller: Controller | None = None, headless: bool = False) -> None:
        pygame.init()
        window_size = (settings.GAME_WIDTH * settings.WINDOW_SCALE, settings.GAME_HEIGHT * settings.WINDOW_SCALE)
        self.window = pygame.display.set_mode(window_size, pygame.HIDDEN if headless else 0)
        pygame.display.set_caption(settings.WINDOW_TITLE)
        # すべてこの小さい画面に描いてから、最後にウィンドウへ拡大する
        self.canvas = pygame.Surface((settings.GAME_WIDTH, settings.GAME_HEIGHT))
        self.clock = pygame.time.Clock()

        # 操作役は差し替えられる。AI で動かすときはここに別の Controller を渡す
        self.controller = controller or KeyboardController()
        self.level = Level(STAGE_1)
        self.player = Player(sprite_loader.load_character(settings.PLAYER_CHARACTER), self.level.player_start)
        self.camera = Camera(self.level.pixel_width, self.level.pixel_height)
        self.background = Background()
        self.hud = Hud()

        self.running = True
        self.restart()

    def restart(self) -> None:
        self.level.reset()
        self.controller.reset()
        self.player.respawn(self.level.player_start)
        self.camera.snap_to(pygame.Vector2(self.player.hitbox.center))
        self.collected_coins = 0
        self.cleared = False
        self.elapsed_seconds = 0.0

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN and event.key == settings.KEY_QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN and event.key == settings.KEY_RESTART:
                self.restart()
            else:
                self.controller.handle_event(event)

    def update(self, delta_seconds: float) -> None:
        self.elapsed_seconds += delta_seconds
        # クリア後も操作役には毎フレーム問い合わせる（押した瞬間の記録を持ち越さないため）
        intent = self.controller.get_intent(delta_seconds)
        if self.cleared:
            intent = IDLE_INTENT

        self.player.update(intent, delta_seconds, self.level)

        hitbox = self.player.hitbox
        self.collected_coins += self.level.collect_coins(hitbox)
        if not self.cleared and self.level.reached_goal(hitbox):
            self.cleared = True
        if hitbox.top > self.level.pixel_height + FALL_OUT_MARGIN:
            # 落ちたらスタートに戻す。取ったコインはそのまま
            self.player.respawn(self.level.player_start)
            self.camera.snap_to(pygame.Vector2(self.player.hitbox.center))

        self.camera.update(pygame.Vector2(self.player.hitbox.center), delta_seconds)

    def draw(self) -> None:
        offset = self.camera.offset
        self.background.draw(self.canvas, offset)
        self.level.draw(self.canvas, offset, self.elapsed_seconds)
        self.player.draw(self.canvas, offset)
        self.hud.draw(self.canvas, self.collected_coins, self.level.total_coins, self.elapsed_seconds, self.cleared)

        pygame.transform.scale(self.canvas, self.window.get_size(), self.window)
        pygame.display.flip()

    def step(self, delta_seconds: float) -> None:
        """1 フレーム分進める。テストからも呼べるように分けている。"""
        self.handle_events()
        self.update(min(delta_seconds, settings.MAX_FRAME_SECONDS))
        self.draw()

    def run(self) -> None:
        try:
            while self.running:
                delta_seconds = self.clock.tick(settings.TARGET_FPS) / 1000
                self.step(delta_seconds)
        finally:
            pygame.quit()
