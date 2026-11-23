"""起動用。 python main.py で始まる。"""

from prompt_game.app import Game


def main() -> None:
    Game().run()


if __name__ == "__main__":
    main()
