from pico2d import *

import game_framework
import game_world
from background import Background, WALL, OBJECT
from collision import draw_bb, push_out_offset
from hud import ElementHud
from kai import Kai, DIRECTION_ROWS

# 중앙 코어실(core_bg.png): 스테이지 3의 격리 실험실에서 중앙 코어 문으로 들어오면 나오는 단계 (AEGIS 보스 방)
CORE_IMAGE = 'sprite_sheet/sprite_sheet_bg/core_bg.png'
# 통과할 수 없는 벽과 물체: core_bg.png 기준 (left, top, right, bottom), 위에서부터의 픽셀 좌표
CORE_OBSTACLES = [
    # 외벽
    (0, 0, 1024, 130, WALL),     # 위 (서버 랙, AEGIS 화면, 합금 출구 포함)
    (0, 705, 1024, 768, WALL),   # 아래 (오른쪽 아래 입구 포함)
    (0, 0, 64, 768, WALL),       # 왼쪽
    (960, 0, 1024, 768, WALL),   # 오른쪽
    # 가운데 코어 받침대 (둘레의 작은 원판과 전선은 바닥이라 지나갈 수 있음)
    (400, 362, 628, 490, OBJECT),
]
KAI_START_IMAGE_POS = (864, 660)  # 시작 위치: 오른쪽 아래 입구 안쪽 발판 (위에서부터의 픽셀 좌표)

show_bbs = False  # F1로 충돌 박스 표시 토글
carried_stats = None  # 이전 단계에서 넘겨받은 (HP, 에너지, 물/전기의 초능력을 얻었는지), 없으면 처음 값
# 디버깅용: 이전 단계 없이 중앙 코어실부터 시작하면(Element_Escape.py에서 바로 실행) 물/전기 공격을 가진 상태로 시작
DEBUG_START_WITH_POWERS = True


def carry_over(kai):
    """이전 단계의 카이 HP, 에너지, 물/전기의 초능력을 이 단계로 넘김 (fade_to 전에 호출)"""
    global carried_stats
    carried_stats = (kai.hp, kai.energy, kai.water_unlocked, kai.electric_unlocked)


def update_obstacles():
    game_world.obstacles = background.get_obstacles()


def obstacle_bbs():
    return [bb for bb, _, _ in game_world.obstacles]


def init():
    global background, kai, hud
    width, height = get_canvas_width(), get_canvas_height()
    background = Background(width, height, CORE_IMAGE, None, CORE_OBSTACLES)
    update_obstacles()
    game_world.hittables = []
    game_world.electric_targets = []
    game_world.plasma_targets = []
    hud = ElementHud()
    kai = Kai(0, 0)
    if carried_stats:
        kai.hp, kai.energy, kai.water_unlocked, kai.electric_unlocked = carried_stats
    elif DEBUG_START_WITH_POWERS:
        kai.water_unlocked = kai.electric_unlocked = True
    start_x, start_y = KAI_START_IMAGE_POS
    kai.place_feet_at(background.to_canvas_x(start_x), background.to_canvas_y(start_y))
    kai.row = DIRECTION_ROWS[(0, 1)]  # 입구에서 안쪽(위)을 바라봄


def finish():
    game_world.objects.clear()
    game_world.hittables = []
    game_world.electric_targets = []
    game_world.plasma_targets = []


def handle_events():
    global show_bbs
    for event in get_events():
        if event.type == SDL_QUIT:
            game_framework.quit()
        elif event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            import title_mode  # 순환 import를 피해 여기서 불러옴
            game_framework.fade_to(title_mode)
            return
        elif event.type == SDL_KEYDOWN and event.key == SDLK_F1:
            show_bbs = not show_bbs
        else:
            kai.handle_event(event)


def update(frame_time):
    update_obstacles()
    # 서 있던 자리에 장애물이 생기면 끼어서 못 움직이므로 밀어냄
    offset = push_out_offset(kai.get_bb(), obstacle_bbs())
    if offset:
        kai.x += offset[0]
        kai.y += offset[1]
    kai.update(frame_time, obstacle_bbs())
    game_world.update(frame_time)
    hud.update(frame_time, kai)


def draw():
    background.draw()
    kai.draw()
    game_world.draw()
    hud.draw(kai.active_elements())
    if show_bbs:
        for bb in obstacle_bbs():
            draw_bb(bb)
        draw_bb(kai.get_bb())
