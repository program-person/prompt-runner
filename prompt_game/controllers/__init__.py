# __init__.py はフォルダを Python のパッケージ（まとまり）として扱うためのファイル。
# ここで読み込んでおくと、他のファイルから
#   from prompt_game.controllers import KeyboardController
# のように、中のファイル名を書かずに使える
from prompt_game.controllers.base import Controller
from prompt_game.controllers.keyboard import KeyboardController
from prompt_game.controllers.plan import PlanController

# from prompt_game.controllers import * としたときに読み込まれる名前の一覧
__all__ = ["Controller", "KeyboardController", "PlanController"]
