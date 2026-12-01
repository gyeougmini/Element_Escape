import ctypes

from pico2d import *
from sdl2.sdlttf import TTF_SizeUTF8

import game_framework
from background import Background
from dialogue import FONT_PATH
from gate import Gate
from kai import FAINT_IMAGE, FAINT_FRAME_SIZE, FAINT_SCALE, FAINT_FRAME_TIMES

# 게임 오버: 카이의 HP가 0이 되어 기절하면 나오는 화면
#   처음 갇혀 있던 감방 No.07(cell_bg.png)에 카이가 쓰러진 채 다시 갇혀 있고, 문구가 차례로 나온 뒤 타이틀로 돌아감
KAI_IMAGE_POS = (560, 305)  # play_mode의 시작 자리와 같은 감방 바닥 '07' 글자 (위에서부터의 픽셀 좌표)
DIM_ALPHA = 150             # 감방을 어둡게
LINES = ['카이는 정신을 잃었다...', '눈을 떠 보니, 다시 감방 No.07이었다.']
LINE_START = (0.8, 2.6)     # 문구가 나타나기 시작하는 시각 (초)
LINE_FADE = 0.8
TEXT_Y = 150                # 첫 줄 높이 (캔버스 아래에서부터)
LINE_GAP = 48
FONT_SIZE = 30
TEXT_COLOR = (235, 225, 225)
SHOW_TIME = 6.0             # 이만큼 보여 준 뒤 타이틀로 (클릭이나 키를 누르면 SKIP_AFTER 뒤로는 바로)
SKIP_AFTER = 2.0


def init():
    global background, gate, faint_image, font, time, leaving
    width, height = get_canvas_width(), get_canvas_height()
    background = Background(width, height)
    background.set_dark(True)  # 정전된 감방처럼 어둡게
    gate = Gate(background)
    gate.set_dark(True)
    faint_image = load_image(FAINT_IMAGE)
    font = load_font(FONT_PATH, FONT_SIZE)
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
    if time >= SHOW_TIME:
        go_to_title()


def draw_line(text, y, alpha):
    text_w, text_h = ctypes.c_int(), ctypes.c_int()
    TTF_SizeUTF8(font.font, text.encode('utf-8'), ctypes.byref(text_w), ctypes.byref(text_h))
    color = tuple(int(c * alpha) for c in TEXT_COLOR)  # 검은 띠 위라 어둡게 하면 서서히 나타나 보임
    font.draw(get_canvas_width() / 2 - text_w.value / 2, y, text, color)


def draw():
    width, height = get_canvas_width(), get_canvas_height()
    background.draw()
    # 쓰러진 카이 (기절 시트의 마지막 프레임: 쓰러진 채 연기)
    size = FAINT_FRAME_SIZE * FAINT_SCALE
    x, y = background.to_canvas_x(KAI_IMAGE_POS[0]), background.to_canvas_y(KAI_IMAGE_POS[1])
    faint_image.clip_draw(len(FAINT_FRAME_TIMES) * FAINT_FRAME_SIZE, 0, FAINT_FRAME_SIZE, FAINT_FRAME_SIZE,
                          x, y + size / 2 - 8, size, size)
    gate.draw()  # 카이는 창살 안쪽
    draw_rectangle(0, 0, width, height, 0, 0, 0, DIM_ALPHA, filled=True)
    # 아래쪽 문구 띠
    draw_rectangle(0, TEXT_Y - LINE_GAP - 40, width, TEXT_Y + 40, 0, 0, 0, 200, filled=True)
    for i, (text, start) in enumerate(zip(LINES, LINE_START)):
        alpha = max(0.0, min(1.0, (time - start) / LINE_FADE))
        if alpha > 0:
            draw_line(text, TEXT_Y - i * LINE_GAP, alpha)
