"""AI への指示を打つ入力欄と、AI の返事・エラーの表示。

日本語を読みやすく出すため、ゲーム画面（320×180）ではなく拡大後のウィンドウに直接描く。
"""

from enum import Enum

import pygame

# Windows に最初から入っている日本語フォントを、見つかった順に使う
JAPANESE_FONT_NAMES = ["yugothicui", "yugothic", "meiryo", "msgothic"]
FONT_SIZE = 26
SMALL_FONT_SIZE = 20
PADDING = 14
MAX_INPUT_CHARS = 120  # 長すぎる指示は AI の負担になるだけなので切る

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
CARET_BLINK_SECONDS = 0.5


class StatusKind(str, Enum):
    INFO = "info"
    THINKING = "thinking"
    ERROR = "error"


def load_japanese_font(size: int) -> pygame.font.Font:
    path = pygame.font.match_font(JAPANESE_FONT_NAMES)
    if path is None:
        print("日本語フォントが見つからないため、標準フォントを使います（日本語は表示できません）")
    return pygame.font.Font(path, size)


class PromptBox:
    def __init__(self) -> None:
        self._font = load_japanese_font(FONT_SIZE)
        self._small_font = load_japanese_font(SMALL_FONT_SIZE)
        self.is_open = False
        self.text = ""
        # IME で変換中の文字（まだ確定していない）
        self._composition = ""
        self._status = ""
        self._status_kind = StatusKind.INFO
        # 最後に送った指示。AI の返事が来ても消さずに、何と頼んだかを見えるようにしておく
        self._instruction = ""
        self._blink_seconds = 0.0
        # SDL は起動時から文字入力を受け付けているので、入力欄を開くまで止めておく
        pygame.key.stop_text_input()

    # --- 開け閉め ---

    def open(self, window_size: tuple[int, int]) -> None:
        self.is_open = True
        self.text = ""
        self._composition = ""
        pygame.key.start_text_input()
        # IME の変換候補ウィンドウを入力欄の近くに出す
        pygame.key.set_text_input_rect(self._input_rect(window_size))

    def close(self) -> None:
        self.is_open = False
        self._composition = ""
        pygame.key.stop_text_input()

    def set_status(self, message: str, kind: StatusKind = StatusKind.INFO) -> None:
        self._status = message
        self._status_kind = kind

    def set_instruction(self, instruction: str) -> None:
        self._instruction = instruction

    # --- 入力 ---

    def handle_event(self, event: pygame.event.Event) -> str | None:
        """入力欄が開いているときのイベントを処理する。送信されたら指示の文を返す。"""
        if event.type == pygame.TEXTEDITING:
            self._composition = event.text
        elif event.type == pygame.TEXTINPUT:
            self._composition = ""
            self.text = (self.text + event.text)[:MAX_INPUT_CHARS]
        elif event.type == pygame.KEYDOWN:
            # 変換中の Enter や Backspace は IME が使うので、こちらでは何もしない
            if self._composition:
                return None
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                submitted = self.text.strip()
                self.close()
                return submitted or None
            if event.key == pygame.K_ESCAPE:
                self.close()
            elif event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
        return None

    # --- 描画 ---

    @staticmethod
    def _input_rect(window_size: tuple[int, int]) -> pygame.Rect:
        width, height = window_size
        box_height = FONT_SIZE + PADDING * 2
        return pygame.Rect(PADDING, height - box_height - PADDING, width - PADDING * 2, box_height)

    def _draw_panel(self, window: pygame.Surface, rect: pygame.Rect) -> None:
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        panel.fill(PANEL_COLOR)
        window.blit(panel, rect.topleft)

    def draw(self, window: pygame.Surface, delta_seconds: float, keyboard_enabled: bool) -> None:
        self._blink_seconds = (self._blink_seconds + delta_seconds) % (CARET_BLINK_SECONDS * 2)
        window_size = window.get_size()
        input_rect = self._input_rect(window_size)

        if self.is_open:
            self._draw_panel(window, input_rect)
            pygame.draw.rect(window, BORDER_COLOR, input_rect, width=2)
            x = input_rect.x + PADDING
            y = input_rect.y + PADDING
            if self.text or self._composition:
                rendered = self._font.render(self.text, True, TEXT_COLOR)
                window.blit(rendered, (x, y))
                x += rendered.get_width()
                if self._composition:
                    composition = self._font.render(self._composition, True, COMPOSITION_COLOR)
                    window.blit(composition, (x, y))
                    pygame.draw.line(window, COMPOSITION_COLOR, (x, y + FONT_SIZE + 2), (x + composition.get_width(), y + FONT_SIZE + 2), 2)
                    x += composition.get_width()
            else:
                placeholder = self._font.render("AI への指示を入力（例：穴を跳び越えてゴールまで行って）", True, HINT_COLOR)
                window.blit(placeholder, (x, y))
            if self._blink_seconds < CARET_BLINK_SECONDS:
                pygame.draw.line(window, TEXT_COLOR, (x + 2, y), (x + 2, y + FONT_SIZE), 2)
            status_bottom = input_rect.top - PADDING // 2
        else:
            keyboard_state = "ON" if keyboard_enabled else "OFF"
            hint_text = f"Enter：AI に指示を出す　K：キー操作 {keyboard_state}"
            hint = self._small_font.render(hint_text, True, TEXT_COLOR)
            hint_rect = hint.get_rect(bottomright=(window_size[0] - PADDING, window_size[1] - PADDING))
            self._draw_panel(window, hint_rect.inflate(PADDING, PADDING // 2))
            window.blit(hint, hint_rect)
            status_bottom = hint_rect.top - PADDING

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
