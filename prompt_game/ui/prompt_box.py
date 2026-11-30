"""AI への指示を打つ入力欄と、AI の返事・エラーの表示。

日本語を読みやすく出すため、ゲーム画面（320×180）ではなく拡大後のウィンドウに直接描く。

日本語入力（IME）では、文字は 2 段階で届く。
  - TEXTEDITING：変換中でまだ確定していない文字（例：「あな」→「穴」に変換する前）
  - TEXTINPUT  ：確定した文字
変換中の文字は黄色の下線付きで、確定した文字は白で表示する。
"""

from enum import Enum

import pygame

# Windows に最初から入っている日本語フォントを、見つかった順に使う
JAPANESE_FONT_NAMES = ["yugothicui", "yugothic", "meiryo", "msgothic"]
FONT_SIZE = 26
SMALL_FONT_SIZE = 20
PADDING = 14
MAX_INPUT_CHARS = 120  # 長すぎる指示は AI の負担になるだけなので切る

# 4 つ目の数は不透明度（0 = 透明、255 = 不透明）。少し透けた黒い板にする
PANEL_COLOR = (20, 18, 36, 215)
BORDER_COLOR = (255, 255, 255)
TEXT_COLOR = (255, 255, 255)
HINT_COLOR = (180, 180, 200)
COMPOSITION_COLOR = (251, 242, 54)
INSTRUCTION_COLOR = (150, 210, 255)  # 自分が送った指示（AI の返事と見分けやすい色）
STATUS_COLORS = {
    "info": (255, 255, 255),
    "thinking": (153, 229, 80),
    "error": (255, 120, 120),
}
CARET_BLINK_SECONDS = 0.5  # 入力位置の縦棒（カーソル）が点滅する間隔


# Enum：決まった選択肢に名前を付けたもの。文字列を直接書くより打ち間違いに気づきやすい
class StatusKind(str, Enum):
    """返事の種類。種類によって文字の色を変える。"""

    INFO = "info"
    THINKING = "thinking"
    ERROR = "error"


def load_japanese_font(size: int) -> pygame.font.Font:
    """PC に入っている日本語フォントを探して読み込む。"""
    # match_font は名前の一覧から、PC にあるフォントのファイルの場所を探す（なければ None）
    path = pygame.font.match_font(JAPANESE_FONT_NAMES)
    if path is None:
        print("日本語フォントが見つからないため、標準フォントを使います（日本語は表示できません）")
    return pygame.font.Font(path, size)


class PromptBox:
    def __init__(self) -> None:
        self._font = load_japanese_font(FONT_SIZE)
        self._small_font = load_japanese_font(SMALL_FONT_SIZE)
        self.is_open = False  # 入力欄が開いているか
        self.text = ""  # 確定した入力の文字
        # IME で変換中の文字（まだ確定していない）
        self._composition = ""
        self._status = ""  # AI の返事やエラーの文（改行で複数行にできる）
        self._status_kind = StatusKind.INFO
        # 最後に送った指示。AI の返事が来ても消さずに、何と頼んだかを見えるようにしておく
        self._instruction = ""
        self._blink_seconds = 0.0  # カーソルの点滅に使う経過時間
        # SDL は起動時から文字入力を受け付けているので、入力欄を開くまで止めておく
        pygame.key.stop_text_input()

    # --- 開け閉め ---

    def open(self, window_size: tuple[int, int]) -> None:
        """入力欄を空にして開き、文字入力を受け付け始める。"""
        self.is_open = True
        self.text = ""
        self._composition = ""
        pygame.key.start_text_input()
        # IME の変換候補ウィンドウを入力欄の近くに出す
        pygame.key.set_text_input_rect(self._input_rect(window_size))

    def close(self) -> None:
        """入力欄を閉じ、文字入力の受け付けを止める。"""
        self.is_open = False
        self._composition = ""
        pygame.key.stop_text_input()

    def set_status(self, message: str, kind: StatusKind = StatusKind.INFO) -> None:
        """AI の返事やエラーの文を差し替える。空の文字列を渡すと消える。"""
        self._status = message
        self._status_kind = kind

    def set_instruction(self, instruction: str) -> None:
        self._instruction = instruction

    # --- 入力 ---

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """入力欄が開いているときのイベントを処理する。送信されたら指示の文を返す。"""
        if event.type == pygame.TEXTEDITING:
            # 変換中の文字が変わった
            self._composition = event.text
        elif event.type == pygame.TEXTINPUT:
            # 文字が確定した。入力の後ろに足し、長すぎる分は切る
            self._composition = ""
            self.text = (self.text + event.text)[:MAX_INPUT_CHARS]
        elif event.type == pygame.KEYDOWN:
            # 変換中の Enter や Backspace は IME が使うので、こちらでは何もしない
            if self._composition:
                return None
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                # Enter で送信。前後の空白を取り、空なら何も送らない（None を返す）
                submitted = self.text.strip()
                self.close()
                return submitted or None
            if event.key == pygame.K_ESCAPE:
                self.close()
            elif event.key == pygame.K_BACKSPACE:
                # 最後の 1 文字を消す（[:-1] は「最後の 1 文字を除いた部分」）
                self.text = self.text[:-1]
        return None

    # --- 描画 ---

    @staticmethod
    def _input_rect(window_size: tuple[int, int]) -> pygame.Rect:
        """入力欄の四角（ウィンドウの下端に横いっぱい）。"""
        width, height = window_size
        box_height = FONT_SIZE + PADDING * 2
        return pygame.Rect(PADDING, height - box_height - PADDING, width - PADDING * 2, box_height)

    def _draw_panel(self, window: pygame.Surface, rect: pygame.Rect) -> None:
        """文字の後ろに、少し透けた黒い板を敷く（背景が明るくても文字が読めるように）。"""
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        panel.fill(PANEL_COLOR)
        window.blit(panel, rect.topleft)

    def draw(self, window: pygame.Surface, delta_seconds: float, keyboard_enabled: bool) -> None:
        """入力欄（開いているとき）か操作の案内（閉じているとき）を描き、その上に返事を積む。"""
        # 経過時間を「点滅 2 回分」で割った余りにして、0〜1 秒をくり返す
        self._blink_seconds = (self._blink_seconds + delta_seconds) % (CARET_BLINK_SECONDS * 2)
        window_size = window.get_size()
        input_rect = self._input_rect(window_size)

        if self.is_open:
            # --- 入力欄が開いているとき：枠と、入力中の文字を描く ---
            self._draw_panel(window, input_rect)
            pygame.draw.rect(window, BORDER_COLOR, input_rect, width=2)
            x = input_rect.x + PADDING
            y = input_rect.y + PADDING
            if self.text or self._composition:
                # 確定した文字を描き、その右に変換中の文字（黄色・下線付き）を続けて描く
                rendered = self._font.render(self.text, True, TEXT_COLOR)
                window.blit(rendered, (x, y))
                x += rendered.get_width()
                if self._composition:
                    composition = self._font.render(self._composition, True, COMPOSITION_COLOR)
                    window.blit(composition, (x, y))
                    pygame.draw.line(window, COMPOSITION_COLOR, (x, y + FONT_SIZE + 2), (x + composition.get_width(), y + FONT_SIZE + 2), 2)
                    x += composition.get_width()
            else:
                # 何も打っていないときは、入力例を薄い色で出す
                placeholder = self._font.render("AI への指示を入力（例：穴を跳び越えてゴールまで行って）", True, HINT_COLOR)
                window.blit(placeholder, (x, y))
            # 前半の 0.5 秒だけカーソルを描く → 点滅して見える
            if self._blink_seconds < CARET_BLINK_SECONDS:
                pygame.draw.line(window, TEXT_COLOR, (x + 2, y), (x + 2, y + FONT_SIZE), 2)
            status_bottom = input_rect.top - PADDING // 2
        else:
            # --- 閉じているとき：右下に操作の案内を出す ---
            keyboard_state = "ON" if keyboard_enabled else "OFF"
            hint_text = f"Enter：AI に指示を出す　K：キー操作 {keyboard_state}"
            hint = self._small_font.render(hint_text, True, TEXT_COLOR)
            hint_rect = hint.get_rect(bottomright=(window_size[0] - PADDING, window_size[1] - PADDING))
            self._draw_panel(window, hint_rect.inflate(PADDING, PADDING // 2))
            window.blit(hint, hint_rect)
            status_bottom = hint_rect.top - PADDING

        # --- 自分の指示と AI の返事を、(文, 色) の組にして並べる ---
        lines: list[tuple[str, tuple[int, int, int]]] = []
        if self._instruction:
            lines.append((f"あなた：{self._instruction}", INSTRUCTION_COLOR))
        if self._status:
            color = STATUS_COLORS[self._status_kind.value]
            lines.extend((line, color) for line in self._status.split("\n"))

        if lines:
            max_width = window_size[0] - PADDING * 6
            # 下の行から上へ積む（1 行目が一番上に来る）
            for line, color in reversed(lines):
                status = self._font.render(self._fit(line, max_width), True, color)
                status_rect = status.get_rect(bottomleft=(PADDING * 2, status_bottom))
                self._draw_panel(window, status_rect.inflate(PADDING * 2, PADDING // 2))
                window.blit(status, status_rect)
                status_bottom = status_rect.top - PADDING

    def _fit(self, line: str, max_width: int) -> str:
        """ウィンドウからはみ出す文は末尾を「…」にして切る。"""
        if self._font.size(line)[0] <= max_width:
            return line
        while line and self._font.size(line + "…")[0] > max_width:
            line = line[:-1]
        return line + "…"
