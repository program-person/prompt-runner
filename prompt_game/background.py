"""背景（空・雲・山）。奥のものほどゆっくり動かして奥行きを出す。

この「奥ほどゆっくり動かす」見せ方を多重スクロール（パララックス）という。
空・雲・山の絵は起動時に 1 回だけ作っておき、毎フレームは貼り付けるだけにする。
"""

import math

import pygame

from prompt_game import settings
from prompt_game.graphics import pixel_art
from prompt_game.graphics.sprite_loader import surface_from_pixel_map

# 色は (赤, 緑, 青) を 0〜255 で表す
SKY_TOP_COLOR = (95, 205, 228)
SKY_BOTTOM_COLOR = (203, 219, 252)
SKY_BANDS = 6  # グラデーションを段階的にして、ドット絵らしく見せる

FAR_HILL_COLOR = (153, 229, 80)
NEAR_HILL_COLOR = (106, 190, 48)

# 奥行きの係数：カメラの移動量にこれをかけた分だけ動く（0 = 動かない、1 = 地面と同じ）
CLOUD_PARALLAX = 0.15
FAR_HILL_PARALLAX = 0.3
NEAR_HILL_PARALLAX = 0.55

# (横位置, 高さ) の組。画面幅 + 余白の周期で繰り返す
CLOUD_POSITIONS = [(20, 18), (130, 34), (230, 12), (330, 28)]
CLOUD_REPEAT_WIDTH = 400


class Background:
    def __init__(self) -> None:
        # 背景の絵を先に作っておく
        self._sky = self._build_sky()
        self._cloud = surface_from_pixel_map(pixel_art.CLOUD, pixel_art.CLOUD_PALETTE)
        self._far_hills = self._build_hills(FAR_HILL_COLOR, base_height=70, amplitude=18, wavelength=90, step=4)
        self._near_hills = self._build_hills(NEAR_HILL_COLOR, base_height=45, amplitude=12, wavelength=60, step=2)

    @staticmethod
    def _build_sky() -> pygame.Surface:
        """上から下へ色が少しずつ変わる空の絵を作る。"""
        sky = pygame.Surface((settings.GAME_WIDTH, settings.GAME_HEIGHT))
        band_height = math.ceil(settings.GAME_HEIGHT / SKY_BANDS)
        for band in range(SKY_BANDS):
            # ratio は一番上の帯で 0、一番下の帯で 1。その割合で上の色と下の色を混ぜる
            ratio = band / (SKY_BANDS - 1)
            color = [round(top + (bottom - top) * ratio) for top, bottom in zip(SKY_TOP_COLOR, SKY_BOTTOM_COLOR)]
            sky.fill(color, pygame.Rect(0, band * band_height, settings.GAME_WIDTH, band_height))
        return sky

    @staticmethod
    def _build_hills(color, base_height: int, amplitude: int, wavelength: int, step: int) -> pygame.Surface:
        """横にループできる山並み。幅を wavelength の整数倍にして、つなぎ目をなくす。"""
        repeats = math.ceil(settings.GAME_WIDTH / wavelength) + 1
        width = wavelength * repeats
        height = base_height + amplitude
        # SRCALPHA：透明な部分を持てる絵にする（山の上の空の部分を透明にするため）
        hills = pygame.Surface((width, height), pygame.SRCALPHA)
        # 細い縦の棒を横に並べて山の形にする。棒の高さは sin の波で上下させる
        for x in range(0, width, step):
            wave = math.sin(x / wavelength * 2 * math.pi)
            # 高さを step 単位にそろえて、なめらかすぎない段々の稜線にする
            column_height = base_height + round(wave * amplitude / step) * step
            hills.fill(color, pygame.Rect(x, height - column_height, step, column_height))
        return hills

    def _draw_looping(self, surface: pygame.Surface, image: pygame.Surface, scroll_x: float, y: int) -> None:
        """同じ絵を横に並べて、画面の端から端まで隙間なく描く。"""
        width = image.get_width()
        # % width で「絵 1 枚分の中でどれだけずれているか」を出し、画面の左外から描き始める
        start_x = -int(scroll_x) % width - width
        x = start_x
        while x < settings.GAME_WIDTH:
            surface.blit(image, (x, y))
            x += width

    def draw(self, surface: pygame.Surface, camera_offset: pygame.Vector2) -> None:
        """空 → 雲 → 遠くの山 → 近くの山の順に描く（奥から順に重ねる）。"""
        surface.blit(self._sky, (0, 0))

        # 雲はカメラの動きの 15% だけ動く。% で画面の外に出た雲を反対側に戻して繰り返す
        cloud_scroll = camera_offset.x * CLOUD_PARALLAX
        for base_x, cloud_y in CLOUD_POSITIONS:
            x = (base_x - cloud_scroll) % CLOUD_REPEAT_WIDTH - self._cloud.get_width()
            surface.blit(self._cloud, (int(x), cloud_y))

        # 山はカメラの縦移動にも少しだけついていく
        vertical_shift = int(camera_offset.y * FAR_HILL_PARALLAX)
        far_y = settings.GAME_HEIGHT - self._far_hills.get_height() - vertical_shift
        self._draw_looping(surface, self._far_hills, camera_offset.x * FAR_HILL_PARALLAX, far_y)
        near_y = settings.GAME_HEIGHT - self._near_hills.get_height() - int(camera_offset.y * NEAR_HILL_PARALLAX)
        self._draw_looping(surface, self._near_hills, camera_offset.x * NEAR_HILL_PARALLAX, near_y)
