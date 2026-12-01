import ctypes

from pico2d import *
from sdl2.sdlttf import TTF_SizeUTF8

import save_data
import sound
from button import Button
from dialogue import FONT_PATH

# 설정 창: 게임 중에는 왼쪽 위 톱니바퀴 버튼이나 ESC로 열고, 타이틀에서는 설정 버튼으로 엶
#   배경음악/효과음 크기를 막대(슬라이더)로 조절하고, 게임 중이면 '저장하고 메뉴로'로 저장한 뒤 타이틀로 돌아감
#   창이 열려 있는 동안 게임은 멈춤 (game_framework가 모드의 update를 부르지 않음)
GEAR_IMAGE = 'sprite_sheet/sprite_sheet_bg/title_bg_option.png'  # 타이틀의 설정 버튼과 같은 그림 (64x64, 8프레임)
GEAR_SIZE = 64
GEAR_MARGIN = 40          # 화면 왼쪽 위 구석에서 톱니바퀴 버튼 가운데까지

PANEL_W, PANEL_H = 560, 420
PANEL_COLOR = (10, 22, 16, 235)
BORDER_COLOR = (90, 230, 130)
DIM_ALPHA = 150
TEXT_COLOR = (225, 255, 230)
SUB_COLOR = (140, 190, 150)
TITLE_SIZE, LABEL_SIZE, SMALL_SIZE = 32, 22, 16

SLIDER_X, SLIDER_W = -90, 260   # 슬라이더 막대의 왼쪽 끝(창 가운데 기준)과 길이
SLIDER_H, KNOB_W, KNOB_H = 8, 14, 26
SLIDER_ROWS = (('music', '배경음악', 90), ('sfx', '효과음', 20))  # (이름, 글자, 창 가운데에서의 높이)
BUTTON_W, BUTTON_H = 300, 50
SAMPLE_SOUND = 'enemy_hit'      # 효과음 크기를 바꾸면 들려주는 소리

is_open = False
in_game = False     # 게임 중에 열었는지 (타이틀에서 열면 저장 버튼이 없음)
on_save_and_quit = None  # '저장하고 메뉴로'를 눌렀을 때 부를 함수 (game_framework가 정함)
hover = None
dragging = None
fonts = None
gear = None


def load():
    global fonts, gear
    if fonts is None:
        fonts = {size: load_font(FONT_PATH, size) for size in (TITLE_SIZE, LABEL_SIZE, SMALL_SIZE)}
        gear = Button(GEAR_IMAGE, GEAR_SIZE, GEAR_SIZE, GEAR_MARGIN, get_canvas_height() - GEAR_MARGIN, open_menu)


def center():
    return get_canvas_width() / 2, get_canvas_height() / 2


def open_menu(game=True):
    global is_open, in_game, dragging
    load()
    is_open, in_game, dragging = True, game, None


def close_menu():
    global is_open, dragging
    is_open, dragging = False, None
    save_data.save_settings()


# ---------------- 자리 ----------------
def slider_track(dy):
    cx, cy = center()
    return cx + SLIDER_X, cy + dy - SLIDER_H / 2, cx + SLIDER_X + SLIDER_W, cy + dy + SLIDER_H / 2


def slider_hit_box(dy):
    left, bottom, right, top = slider_track(dy)
    return left - KNOB_W, bottom - KNOB_H / 2, right + KNOB_W, top + KNOB_H / 2


def menu_buttons():
    """이름 -> (글자, 박스)"""
    cx, cy = center()
    if in_game:
        items = [('resume', '계속하기', -70), ('save_quit', '저장하고 메뉴로', -135)]
    else:
        items = [('close', '닫기', -100)]
    return {name: (label, (cx - BUTTON_W / 2, cy + dy - BUTTON_H / 2, cx + BUTTON_W / 2, cy + dy + BUTTON_H / 2))
            for name, label, dy in items}


def contains(box, x, y):
    left, bottom, right, top = box
    return left <= x <= right and bottom <= y <= top


def get_value(name):
    return sound.music_volume if name == 'music' else sound.sfx_volume


def set_value_from_x(name, x):
    left, _, right, _ = slider_track(0)
    v = round((x - left) / (right - left) * 20) / 20  # 5% 단위
    if name == 'music':
        sound.set_music_volume(v)
    else:
        sound.set_sfx_volume(v)


# ---------------- 입력 ----------------
def press(name):
    if name in ('resume', 'close'):
        close_menu()
    elif name == 'save_quit':
        close_menu()
        if on_save_and_quit:
            on_save_and_quit()


def handle_open_events(events):
    """창이 열려 있을 때: 창 닫기(SDL_QUIT) 말고는 모두 가져가고, 남은 입력을 돌려줌"""
    global hover, dragging
    remaining = []
    for event in events:
        if event.type == SDL_QUIT:
            remaining.append(event)
        elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            close_menu()
        elif event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP):
            x, y = event.x, get_canvas_height() - 1 - event.y
            if event.type == SDL_MOUSEMOTION:
                hover = next((name for name, (_, box) in menu_buttons().items() if contains(box, x, y)), None)
                if dragging:
                    set_value_from_x(dragging, x)
            elif event.button != SDL_BUTTON_LEFT:
                continue
            elif event.type == SDL_MOUSEBUTTONDOWN:
                for name, _, dy in SLIDER_ROWS:
                    if contains(slider_hit_box(dy), x, y):
                        dragging = name
                        set_value_from_x(name, x)
                for name, (_, box) in menu_buttons().items():
                    if contains(box, x, y):
                        press(name)
                        break
            else:
                if dragging == 'sfx':
                    sound.play(SAMPLE_SOUND)  # 바꾼 효과음 크기를 들려줌
                dragging = None
    return remaining


def handle_closed_events(events):
    """게임 중 창이 닫혀 있을 때: 톱니바퀴 버튼 클릭이나 ESC로 창을 엶. 나머지 입력은 돌려줌"""
    load()
    remaining = []
    for event in events:
        if event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            open_menu(True)
            continue
        if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
            gear.handle_event(event)  # 마우스를 올리면 불이 켜지고, 누르면 open_menu
            x, y = event.x, get_canvas_height() - 1 - event.y
            if event.type == SDL_MOUSEBUTTONDOWN and gear.contains(x, y):
                continue  # 버튼을 누른 클릭은 게임(공격)으로 넘기지 않음
        remaining.append(event)
    return remaining


def update(frame_time):
    if gear:
        gear.update(frame_time)


# ---------------- 그리기 ----------------
def draw_text_center(size, x, y, text, color=TEXT_COLOR):
    # font.draw는 x가 글자 왼쪽 끝이므로 글자 폭을 재서 가운데 정렬
    font = fonts[size]
    text_w, text_h = ctypes.c_int(), ctypes.c_int()
    TTF_SizeUTF8(font.font, text.encode('utf-8'), ctypes.byref(text_w), ctypes.byref(text_h))
    font.draw(x - text_w.value / 2, y, text, color)


def draw_gear():
    load()
    gear.draw()


def draw_panel():
    load()
    w, h = get_canvas_width(), get_canvas_height()
    cx, cy = center()
    draw_rectangle(0, 0, w, h, 0, 0, 0, DIM_ALPHA, filled=True)
    left, bottom, right, top = cx - PANEL_W / 2, cy - PANEL_H / 2, cx + PANEL_W / 2, cy + PANEL_H / 2
    draw_rectangle(left, bottom, right, top, *PANEL_COLOR, filled=True)
    for i in range(3):
        draw_rectangle(left + i, bottom + i, right - i, top - i, *BORDER_COLOR)
    draw_text_center(TITLE_SIZE, cx, top - 40, '설정')
    for name, label, dy in SLIDER_ROWS:
        y = cy + dy
        fonts[LABEL_SIZE].draw(left + 40, y, label, TEXT_COLOR)
        t_left, t_bottom, t_right, t_top = slider_track(dy)
        value = get_value(name)
        knob_x = t_left + (t_right - t_left) * value
        draw_rectangle(t_left, t_bottom, t_right, t_top, 40, 60, 48, 255, filled=True)
        draw_rectangle(t_left, t_bottom, knob_x, t_top, *BORDER_COLOR, 255, filled=True)
        draw_rectangle(knob_x - KNOB_W / 2, y - KNOB_H / 2, knob_x + KNOB_W / 2, y + KNOB_H / 2,
                       *(TEXT_COLOR if dragging == name else BORDER_COLOR), 255, filled=True)
        fonts[LABEL_SIZE].draw(t_right + 24, y, f'{round(value * 100)}%', TEXT_COLOR)
    for name, (label, box) in menu_buttons().items():
        lit = hover == name
        draw_rectangle(*box, *((40, 110, 60) if lit else (22, 48, 32)), 255, filled=True)
        draw_rectangle(*box, *BORDER_COLOR)
        b_left, b_bottom, b_right, b_top = box
        draw_text_center(LABEL_SIZE, (b_left + b_right) / 2, (b_bottom + b_top) / 2, label,
                         (255, 255, 255) if lit else TEXT_COLOR)
    if in_game:
        draw_text_center(SMALL_SIZE, cx, bottom + 22, '저장하면 지금 방의 처음부터 이어서 할 수 있어요', SUB_COLOR)
