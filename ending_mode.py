import ctypes

from pico2d import *
from sdl2.sdlttf import TTF_SizeUTF8

import game_framework
from dialogue import FONT_PATH

# 엔딩: AEGIS를 쓰러뜨리고 합금 출구로 나가면 나오는 화면
#   검은 화면 가운데에 탈출과 자유를 얻었다는 문구가 한 줄씩 나타났다가, 모두 사라지면 타이틀로 돌아감
LINES = [
    ('카이는 ARC 연구소를 탈출했다.', 1.0),
    ('차가운 밤공기가 폐 속 깊이 스며든다.', 3.0),
    ('마침내, 자유다.', 5.2),
]
FONT_SIZE, BIG_FONT_SIZE = 30, 40
LINE_GAP = 64
LINE_FADE = 1.0
TEXT_COLOR = (240, 240, 240)
LAST_COLOR = (140, 255, 170)   # 마지막 줄은 크게, 과학 노트 같은 초록빛으로
FADE_OUT_START = 9.5           # 모든 문구가 함께 사라지기 시작하는 시각
FADE_OUT_TIME = 1.5
SKIP_AFTER = 2.0               # 이 시간이 지나면 클릭이나 키로 바로 타이틀로


def init():
    global font, big_font, time, leaving
    font = load_font(FONT_PATH, FONT_SIZE)
    big_font = load_font(FONT_PATH, BIG_FONT_SIZE)
    time = 0.0
    leaving = False


def finish():
    pass


def go_to_title():
    global leaving
    if not leaving:
        leaving = True
        import title_mode  # 순환 import를 피해 여기서 불러옴
        game_framework.fade_to(title_mode)


def handle_events():
    for event in game_framework.take_events():
        if event.type == SDL_QUIT:
            game_framework.quit()
        elif event.type in (SDL_KEYDOWN, SDL_MOUSEBUTTONDOWN) and time >= SKIP_AFTER:
            go_to_title()


def update(frame_time):
    global time
    time += frame_time
    if time >= FADE_OUT_START + FADE_OUT_TIME:
        go_to_title()


def draw():
    width, height = get_canvas_width(), get_canvas_height()
    draw_rectangle(0, 0, width, height, 0, 0, 0, 255, filled=True)
    fade_out = 1.0 - max(0.0, min(1.0, (time - FADE_OUT_START) / FADE_OUT_TIME))
    first_y = height / 2 + (len(LINES) - 1) * LINE_GAP / 2
    for i, (text, start) in enumerate(LINES):
        alpha = max(0.0, min(1.0, (time - start) / LINE_FADE)) * fade_out
        if alpha <= 0:
            continue
        last = i == len(LINES) - 1
        f = big_font if last else font
        color = tuple(int(c * alpha) for c in (LAST_COLOR if last else TEXT_COLOR))  # 검은 화면이라 어둡게 = 흐리게
        text_w, text_h = ctypes.c_int(), ctypes.c_int()
        TTF_SizeUTF8(f.font, text.encode('utf-8'), ctypes.byref(text_w), ctypes.byref(text_h))
        f.draw(width / 2 - text_w.value / 2, first_y - i * LINE_GAP, text, color)
