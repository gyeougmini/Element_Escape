import ctypes

from pico2d import *
from sdl2.sdlttf import TTF_SizeUTF8

import science_book
from dialogue import FONT_PATH
from science_notes import SCIENCE_NOTES

NOTICE_IMAGE = 'sprite_sheet/sprite_sheet_dialugue/notice_slide_box.png'
FRAME_WIDTH, FRAME_HEIGHT = 512, 128  # 8프레임: 위에서 내려오며 펼쳐지고 7번 프레임에서 다 나옴
FRAMES = 8
SLIDE_FPS = 24
TEXT_CENTER_Y = 60   # 다 펼쳐진 상자 안에서 글자(여러 줄이면 전체) 중심의 y (프레임 위쪽 기준 픽셀)
FONT_SIZE = 28
LINE_SPACING = 34    # 문구에 '\n'이 있을 때 줄 사이 간격
TEXT_COLOR = (235, 235, 235)

# 과학 노트: 원소 반응이 처음 일어났을 때 그 원리를 알려 주는 초록색 안내창 (모양과 움직임은 안내창과 같음)
SCIENCE_IMAGE = 'sprite_sheet/sprite_sheet_dialugue/science_note_slide_box.png'
SCIENCE_TEXT_COLOR = (225, 255, 230)
SCIENCE_LABEL = '과학 노트'
SCIENCE_LABEL_SIZE = 16
SCIENCE_LABEL_POS = (46, 18)   # 다 펼쳐진 상자의 왼쪽 위에서 글자 왼쪽 끝, 글자 중심까지 (픽셀)
SCIENCE_LABEL_COLOR = (140, 255, 170)

science_seen = set()    # 이미 보여 준 과학 노트 (게임을 켜는 동안 반응마다 한 번만)
science_pending = []    # 보여 줄 차례를 기다리는 과학 노트: (반응 키, 문구, 보여 주는 시간, 나타나기 전 기다리는 시간)


def request_science(key):
    """원소 반응(key: science_notes.SCIENCE_NOTES의 키)이 처음 일어났으면 과학 노트를 보여 달라고 함.
    지금 단계의 NoticeQueue가 보여 주던 안내가 끝나면 다른 안내보다 먼저 보여 줌"""
    if key in science_seen:
        return
    science_seen.add(key)
    science_pending.extend((key, *spec) for spec in SCIENCE_NOTES[key])


class Notice:
    """화면 위쪽 가운데에 내려왔다가, hold_time 동안 문구를 보여주고, 다시 올라가는 안내창"""
    font = None

    image_path = NOTICE_IMAGE
    text_color = TEXT_COLOR

    def __init__(self, text, hold_time, delay=0.0):
        if Notice.font is None:
            Notice.font = load_font(FONT_PATH, FONT_SIZE)
        self.image = load_image(self.image_path)
        self.text = text
        self.hold_time = hold_time
        self.delay = delay  # 나타나기 전 기다리는 시간
        self.time = 0.0
        self.slide_time = (FRAMES - 1) / SLIDE_FPS

    def is_done(self):
        return self.time >= self.delay + self.slide_time * 2 + self.hold_time

    def update(self, frame_time):
        self.time += frame_time

    def current_frame(self):
        # 등장 전이거나 끝났으면 None
        t = self.time - self.delay
        if t < 0 or self.is_done():
            return None
        if t < self.slide_time:                        # 내려오는 중
            return int(t * SLIDE_FPS)
        t -= self.slide_time
        if t < self.hold_time:                         # 다 펼쳐진 상태
            return FRAMES - 1
        t -= self.hold_time
        return FRAMES - 1 - int(t * SLIDE_FPS)         # 올라가는 중

    def draw(self):
        frame = self.current_frame()
        if frame is None:
            return
        x = get_canvas_width() // 2
        top = get_canvas_height()
        self.image.clip_draw(frame * FRAME_WIDTH, 0, FRAME_WIDTH, FRAME_HEIGHT,
                             x, top - FRAME_HEIGHT / 2)
        if frame == FRAMES - 1:
            # pico2d의 font.draw는 줄바꿈을 못 하므로 '\n'으로 나눠 한 줄씩 그림. 여러 줄이면 묶음 전체가 가운데에 오게 함
            lines = self.text.split('\n')
            first_y = top - TEXT_CENTER_Y + (len(lines) - 1) * LINE_SPACING / 2
            for i, line in enumerate(lines):
                if not line:
                    continue  # pico2d는 빈 문자열을 그리면 오류가 남
                # font.draw는 x가 글자 왼쪽 끝이므로 글자 폭을 재서 가운데 정렬
                text_w, text_h = ctypes.c_int(), ctypes.c_int()
                TTF_SizeUTF8(Notice.font.font, line.encode('utf-8'),
                             ctypes.byref(text_w), ctypes.byref(text_h))
                Notice.font.draw(x - text_w.value / 2, first_y - i * LINE_SPACING, line, self.text_color)
            self.draw_extra(x, top)

    def draw_extra(self, x, top):
        pass  # 다 펼쳐진 상자 위에 더 그릴 것 (ScienceNote의 '과학 노트' 글자)


class ScienceNote(Notice):
    """초록색 과학 노트 안내창: 안내창과 같지만 왼쪽 위에 작게 '과학 노트'라고 적혀 있음"""
    image_path = SCIENCE_IMAGE
    text_color = SCIENCE_TEXT_COLOR
    label_font = None

    def __init__(self, text, hold_time, delay=0.0):
        super().__init__(text, hold_time, delay)
        if ScienceNote.label_font is None:
            ScienceNote.label_font = load_font(FONT_PATH, SCIENCE_LABEL_SIZE)

    def draw_extra(self, x, top):
        label_x, label_y = SCIENCE_LABEL_POS
        ScienceNote.label_font.draw(x - FRAME_WIDTH / 2 + label_x, top - label_y, SCIENCE_LABEL, SCIENCE_LABEL_COLOR)


class NoticeQueue:
    """안내창을 차례로 하나씩 보여 줌. 안내는 (문구, 보여 주는 시간, 나타나기 전 기다리는 시간)
    지금 안내가 다 올라가면 다음 안내가 내려옴"""

    def __init__(self, *specs):
        self.current = None
        self.pending = []
        self.push(*specs)

    def push(self, *specs):
        """안내를 맨 뒤에 붙임"""
        self.pending.extend(specs)

    def show(self, *specs):
        """기다리던 안내를 버리고 지금 안내 다음에 바로 보여 줌 (상황이 바뀌어 지난 안내가 필요 없을 때)"""
        self.pending = list(specs)

    def interrupt(self, *specs):
        """지금 보여 주는 안내까지 끊고 바로 보여 줌 (급한 안내). 과학 노트는 끊지 않고 끝난 뒤에 보여 줌"""
        if not isinstance(self.current, ScienceNote):
            self.current = None
        self.show(*specs)

    def is_idle(self):
        return self.current is None and not self.pending and not science_pending

    def update(self, frame_time):
        if self.current:
            self.current.update(frame_time)
            if self.current.is_done():
                self.current = None
        if self.current is None and science_pending:
            # 과학 노트는 기다리던 다른 안내보다 먼저 보여 줌
            key, text, hold, delay = science_pending.pop(0)
            self.current = ScienceNote(text, hold, delay)
            science_book.unlock(key)  # 안내된 과학 현상은 과학 노트 페이지에 추가됨
        elif self.current is None and self.pending:
            text, hold, delay = self.pending.pop(0)
            self.current = Notice(text, hold, delay)

    def draw(self):
        if self.current:
            self.current.draw()
