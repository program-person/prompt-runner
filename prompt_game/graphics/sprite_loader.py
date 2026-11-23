"""絵を読み込む。assets/ に PNG があればそれを、なければ pixel_art.py のドット絵を使う。"""

from dataclasses import dataclass
from pathlib import Path

import pygame

from prompt_game.graphics import pixel_art

ASSETS_DIR = Path(__file__).resolve().parents[2] / "assets"
CHARACTERS_DIR = ASSETS_DIR / "characters"
TILES_DIR = ASSETS_DIR / "tiles"


class SpriteError(Exception):
    """絵のデータが壊れている、または見つからないとき。"""


def surface_from_pixel_map(rows: list[str], palette: dict[str, pixel_art.Color]) -> pygame.Surface:
    if not rows:
        raise SpriteError("ドット絵が空です")
    width = len(rows[0])
    for row_index, row in enumerate(rows):
        if len(row) != width:
            raise SpriteError(f"ドット絵の {row_index} 行目の幅が {len(row)} です（期待値 {width}）: {row!r}")

    surface = pygame.Surface((width, len(rows)), pygame.SRCALPHA)
    surface.fill((0, 0, 0, 0))
    for y, row in enumerate(rows):
        for x, char in enumerate(row):
            if char == pixel_art.TRANSPARENT_CHAR:
                continue
            if char not in palette:
                raise SpriteError(f"パレットにない文字 {char!r} があります（{y} 行目 {x} 列目）")
            surface.set_at((x, y), palette[char])
    return surface


def _load_png(path: Path) -> pygame.Surface:
    try:
        image = pygame.image.load(str(path))
    except (pygame.error, FileNotFoundError) as error:
        raise SpriteError(f"画像を読み込めません: {path} ({error})") from error
    # convert_alpha は画面ができてからしか使えない。テストなど画面がない場面ではそのまま返す
    if pygame.display.get_surface() is not None:
        return image.convert_alpha()
    return image


def _load_png_frames(folder: Path, animation_name: str) -> list[pygame.Surface]:
    """idle_0.png, idle_1.png ... のように連番で置かれた画像を、番号が途切れるまで読む。"""
    frames = []
    frame_index = 0
    while (path := folder / f"{animation_name}_{frame_index}.png").exists():
        frames.append(_load_png(path))
        frame_index += 1
    return frames


@dataclass
class CharacterSprites:
    """アニメーション名 → 右向きのフレーム一覧。左向きは描画時に反転する。"""

    animations: dict[str, list[pygame.Surface]]

    def frame(self, animation_name: str, frame_index: int, facing_left: bool) -> pygame.Surface:
        frames = self.animations.get(animation_name) or self.animations["idle"]
        surface = frames[frame_index % len(frames)]
        if facing_left:
            return pygame.transform.flip(surface, True, False)
        return surface


REQUIRED_ANIMATIONS = ("idle", "run", "jump")


def load_character(name: str) -> CharacterSprites:
    pixel_definition = pixel_art.CHARACTERS.get(name)
    png_folder = CHARACTERS_DIR / name

    animations: dict[str, list[pygame.Surface]] = {}
    for animation_name in REQUIRED_ANIMATIONS:
        frames = _load_png_frames(png_folder, animation_name) if png_folder.is_dir() else []
        if not frames and pixel_definition is not None:
            pixel_frames = pixel_definition["animations"].get(animation_name, [])
            frames = [surface_from_pixel_map(rows, pixel_definition["palette"]) for rows in pixel_frames]
        if frames:
            animations[animation_name] = frames

    if "idle" not in animations:
        raise SpriteError(
            f"キャラクター {name!r} の idle の絵がありません。"
            f"pixel_art.CHARACTERS に追加するか、{png_folder / 'idle_0.png'} を置いてください"
        )
    return CharacterSprites(animations)


def load_tile(name: str) -> pygame.Surface:
    png_path = TILES_DIR / f"{name}.png"
    if png_path.exists():
        return _load_png(png_path)
    if name not in pixel_art.TILES:
        raise SpriteError(f"タイル {name!r} の絵がありません")
    return surface_from_pixel_map(pixel_art.TILES[name], pixel_art.TILE_PALETTE)
