from pico2d import *

import game_framework
import intro_mode
import save_data
import settings_menu
from button import Button

START_BUTTON_Y = 200
QUIT_BUTTON_Y = 120
# 저장한 게임이 있으면 맨 위에 이어하기 버튼이 생기고, 세 버튼을 조금 촘촘히 내려 연구소 문을 가리지 않게 함
SAVED_BUTTON_YS = (250, 180, 110)  # 이어하기, 게임 시작, 게임 종료
OPTION_BUTTON_MARGIN = 50  # 오른쪽 위 모서리에서 설정 버튼 중심까지의 거리


def start_game():
    save_data.reset_progress()  # 새 게임: 발견한 과학 노트를 비움 (저장 파일은 다시 저장할 때까지 남음)
    game_framework.fade_to(intro_mode)


def continue_game():
    # 저장한 방의 처음부터, 저장할 때의 카이 상태로 이어서 함
    mode = save_data.load_game()
    if mode:
        game_framework.fade_to(mode)


def open_option():
    settings_menu.open_menu(game=False)  # 타이틀에서는 소리 크기만 조절


def init():
    global image, buttons
    image = load_image('sprite_sheet/sprite_sheet_bg/title_bg.png')
    width, height = get_canvas_width(), get_canvas_height()
    saved = save_data.has_save()
    continue_y, start_y, quit_y = SAVED_BUTTON_YS if saved else (None, START_BUTTON_Y, QUIT_BUTTON_Y)
    buttons = [
        Button('sprite_sheet/sprite_sheet_bg/title_bg_start.png', 256, 60, width // 2, start_y, start_game),
        Button('sprite_sheet/sprite_sheet_bg/title_bg_quit.png', 256, 60, width // 2, quit_y, game_framework.quit),
        Button('sprite_sheet/sprite_sheet_bg/title_bg_option.png', 64, 64,
               width - OPTION_BUTTON_MARGIN, height - OPTION_BUTTON_MARGIN, open_option),
    ]
    if saved:
        buttons.append(Button('sprite_sheet/sprite_sheet_bg/title_bg_continue.png', 256, 60,
                              width // 2, continue_y, continue_game))


def finish():
    pass


def handle_events():
    for event in game_framework.take_events():
        if event.type == SDL_QUIT:
            game_framework.quit()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            game_framework.quit()
        else:
            for button in buttons:
                button.handle_event(event)


def update(frame_time):
    for button in buttons:
        button.update(frame_time)


def draw():
    width, height = get_canvas_width(), get_canvas_height()
    image.draw(width // 2, height // 2, width, height)
    for button in buttons:
        button.draw()
