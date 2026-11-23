"""ドット絵のデータ。1 文字が 1 ピクセル。"." は透明。

絵を変えたいときは、ここの文字列を書き換えるか、assets/ に PNG を置く（DESIGN.md 参照）。
新しいキャラクターは CHARACTERS に追加し、settings.PLAYER_CHARACTER で選ぶ。
"""

TRANSPARENT_CHAR = "."

Color = tuple[int, int, int]


# =====================================================================
# キャラクター
# =====================================================================

HERO_PALETTE: dict[str, Color] = {
    "K": (34, 32, 52),  # 輪郭
    "H": (143, 86, 59),  # 髪
    "S": (238, 195, 154),  # 肌
    "W": (255, 255, 255),  # 目の白
    "B": (91, 110, 225),  # 服
    "P": (63, 63, 116),  # ズボン
}

# 頭（9 行）は全フレームで共通なので分けて持つ
_HERO_HEAD = [
    "................",
    "......KKKKK.....",
    ".....KHHHHHK....",
    "....KHHHHHHHK...",
    "....KHSSSSSSK...",
    "....KSSWKSWKK...",
    "....KSSSSSSSK...",
    ".....KSSSSSK....",
    "......KKKKK.....",
]

_HERO_BODY_IDLE = [
    ".....KBBBBBK....",
    "....KSBBBBBSK...",
    "....KSBBBBBSK...",
    ".....KPPPPPK....",
    ".....KPPKPPK....",
    ".....KPK.KPK....",
    ".....KKK.KKK....",
]

_HERO_BODY_RUN_STRIDE = [
    ".....KBBBBBK....",
    "....KSBBBBBSK...",
    ".....KBBBBBK....",
    ".....KPPPPPK....",
    "....KPPK.KPPK...",
    "...KPK....KPK...",
    "...KK......KK...",
]

_HERO_BODY_RUN_PASSING = [
    ".....KBBBBBK....",
    ".....KBBBBSK....",
    ".....KBBBBBK....",
    ".....KPPPPPK....",
    "......KPPPK.....",
    "......KPKK......",
    "......KKK.......",
]

_HERO_BODY_JUMP = [
    "...KSKBBBBBKSK..",
    "....KKBBBBBKK...",
    ".....KBBBBBK....",
    ".....KPPPPPK....",
    "....KPPK.KPPK...",
    "....KKK...KKK...",
    "................",
]

HERO = {
    "palette": HERO_PALETTE,
    "animations": {
        "idle": [_HERO_HEAD + _HERO_BODY_IDLE],
        "run": [_HERO_HEAD + _HERO_BODY_RUN_STRIDE, _HERO_HEAD + _HERO_BODY_RUN_PASSING],
        "jump": [_HERO_HEAD + _HERO_BODY_JUMP],
    },
}

CHARACTERS = {
    "hero": HERO,
}


# =====================================================================
# タイル・アイテム
# =====================================================================

TILE_PALETTE: dict[str, Color] = {
    "K": (34, 32, 52),
    "W": (255, 255, 255),
    "G": (106, 190, 48),  # 草
    "g": (153, 229, 80),  # 草の明るい部分
    "D": (143, 86, 59),  # 土
    "d": (102, 57, 49),  # 土の暗い粒
    "R": (172, 50, 50),  # レンガ
    "r": (217, 87, 99),  # レンガの明るい部分
    "M": (105, 106, 106),  # 目地
    "Y": (251, 242, 54),  # コイン
    "y": (223, 113, 38),  # コインの影
    "F": (217, 87, 99),  # 旗
}

GRASS = [
    "gggggggggggggggg",
    "gGgggGgggGgggGgg",
    "GGGGGGGGGGGGGGGG",
    "DGDDDGDDDDGDDDDG",
    "DDDDDDDDDDDDDDDD",
    "DDdDDDDDDDDdDDDD",
    "DDDDDDDdDDDDDDDD",
    "DDDDDDDDDDDDDDdD",
    "DdDDDDDDDDDDDDDD",
    "DDDDDDdDDDDDDDDD",
    "DDDDDDDDDDdDDDDD",
    "DDDdDDDDDDDDDDDD",
    "DDDDDDDDDDDDDdDD",
    "DDDDDdDDDDDDDDDD",
    "DDDDDDDDDdDDDDDD",
    "DdDDDDDDDDDDDDDD",
]

DIRT = [
    "DDDDDDDDDDDDDDDD",
    "DDdDDDDDDDDdDDDD",
    "DDDDDDDdDDDDDDDD",
    "DDDDDDDDDDDDDDdD",
    "DdDDDDDDDDDDDDDD",
    "DDDDDDdDDDDDDDDD",
    "DDDDDDDDDDdDDDDD",
    "DDDdDDDDDDDDDDDD",
    "DDDDDDDDDDDDDdDD",
    "DDDDDdDDDDDDDDDD",
    "DDDDDDDDDdDDDDDD",
    "DdDDDDDDDDDDDDDD",
    "DDDDDDDDDDDDdDDD",
    "DDDDdDDDDDDDDDDD",
    "DDDDDDDDDDDDDDDD",
    "DDDDDDDdDDDDDDdD",
]

BRICK = [
    "MMMMMMMMMMMMMMMM",
    "RRRRRRRMRRRRRRRR",
    "RrRRRRRMRrRRRRRR",
    "RRRRRRRMRRRRRRRR",
    "MMMMMMMMMMMMMMMM",
    "RRRMRRRRRRRMRRRR",
    "RRRMRRrRRRRMRRrR",
    "RRRMRRRRRRRMRRRR",
    "MMMMMMMMMMMMMMMM",
    "RRRRRRRMRRRRRRRR",
    "RrRRRRRMRrRRRRRR",
    "RRRRRRRMRRRRRRRR",
    "MMMMMMMMMMMMMMMM",
    "RRRMRRRRRRRMRRRR",
    "RRRMRRrRRRRMRRrR",
    "RRRMRRRRRRRMRRRR",
]

COIN = [
    "................",
    "................",
    "................",
    "......KKKK......",
    ".....KYYYYK.....",
    "....KYYWYYYK....",
    "....KYWYYyYK....",
    "....KYWYYyYK....",
    "....KYWYYyYK....",
    "....KYYYYyYK....",
    "....KYYYyyYK....",
    ".....KYYYYK.....",
    "......KKKK......",
    "................",
    "................",
    "................",
]

_GOAL_FLAG = [
    "...KK...........",
    "...KWFFFFFFF....",
    "...KWFFFFFFFF...",
    "...KWFFFFFFFFF..",
    "...KWFFFFFFFF...",
    "...KWFFFFFFF....",
]
_GOAL_POLE_ROW = "...KW..........."
_GOAL_BASE = [
    "..KKKK..........",
    ".KKKKKK.........",
]
_GOAL_HEIGHT = 32
# ゴールは 2 タイル分の高さ。旗と土台の間を支柱で埋める
GOAL = _GOAL_FLAG + [_GOAL_POLE_ROW] * (_GOAL_HEIGHT - len(_GOAL_FLAG) - len(_GOAL_BASE)) + _GOAL_BASE

TILES = {
    "grass": GRASS,
    "dirt": DIRT,
    "brick": BRICK,
    "coin": COIN,
    "goal": GOAL,
}


# =====================================================================
# 背景
# =====================================================================

CLOUD_PALETTE: dict[str, Color] = {
    "W": (255, 255, 255),
    "w": (203, 219, 252),
}

CLOUD = [
    "..........WWWW..........",
    "........WWWWWWWW........",
    "...WWW.WWWWWWWWWW.......",
    "..WWWWWWWWWWWWWWWWWWW...",
    ".WWWWWWWWWWWWWWWWWWWWWW.",
    "WWWWWWWWWWWWWWWWWWWWWWWW",
    "wWWWWWWWWWWWWWWWWWWWWWWw",
    ".wwwwwwwwwwwwwwwwwwwwww.",
]
