"""起動用。 python main.py で始まる。"""

# prompt_game フォルダの app.py に書いてある Game クラス（ゲーム本体）を読み込む
from prompt_game.app import Game


def main() -> None:
    # Game() でゲームを準備し、.run() でウィンドウを閉じるまでゲームを動かし続ける
    Game().run()


# このファイルを直接実行したとき（python main.py）だけ main() を呼ぶ。
# 他のファイルから import されたときは勝手にゲームが始まらない
if __name__ == "__main__":
    main()
