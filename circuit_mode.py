from pico2d import *

import game_framework
import game_world
from background import Background, WALL, OBJECT
from collision import draw_bb, push_out_offset
from hud import ElementHud
from kai import Kai, DIRECTION_ROWS
from shutter import Shutter

# 수용액 회로실(circuit_bg.png): 스테이지 3의 발전실에서 수용액 회로실 문으로 들어오면 나오는 단계
CIRCUIT_IMAGE = 'sprite_sheet/sprite_sheet_bg/circuit_bg.png'
# 통과할 수 없는 벽과 물체: circuit_bg.png 기준 (left, top, right, bottom), 위에서부터의 픽셀 좌표
CIRCUIT_OBSTACLES = [
    # 외벽
    (0, 0, 1024, 135, WALL),     # 위 (NaCl 수용액 수조, 회로도, 격리 실험실 문 포함)
    (0, 705, 1024, 768, WALL),   # 아래 (오른쪽 아래 입구 포함)
    (0, 0, 64, 768, WALL),       # 왼쪽
    (960, 0, 1024, 768, WALL),   # 오른쪽
    # 가운데 '감전 주의' 칸막이 벽: 방을 위아래로 나눔. 가운데 셔터 자리(x 385~512)는 shutter.py가 맡음
    (64, 382, 385, 448, WALL),
    (512, 382, 960, 448, WALL),
    # 아래쪽 구역
    (66, 475, 320, 695, OBJECT),   # 왼쪽 아래 강화 유리 칸 (안에 스위치)
    (318, 578, 448, 638, OBJECT),  # 유리 칸에서 이어진 홈
    (645, 455, 765, 578, OBJECT),  # 증류수 탱크
    (500, 650, 555, 678, OBJECT),  # 아래쪽 가운데 받침대
]
SHUTTER_BOX = (385, 380, 512, 446)  # 가운데 셔터 판 (발전실과 같은 자리)
KAI_START_IMAGE_POS = (864, 650)    # 시작 위치: 오른쪽 아래 입구 안쪽 (위에서부터의 픽셀 좌표)

show_bbs = False  # F1로 충돌 박스 표시 토글
carried_stats = None  # 이전 단계에서 넘겨받은 (HP, 에너지, 물/전기의 초능력을 얻었는지), 없으면 처음 값
# 디버깅용: 이전 단계 없이 수용액 회로실부터 시작하면(Element_Escape.py에서 바로 실행) 물/전기 공격을 가진 상태로 시작
DEBUG_START_WITH_POWERS = True


def carry_over(kai):
    """이전 단계의 카이 HP, 에너지, 물/전기의 초능력을 이 단계로 넘김 (fade_to 전에 호출)"""
    global carried_stats
    carried_stats = (kai.hp, kai.energy, kai.water_unlocked, kai.electric_unlocked)


def update_obstacles():
    # 셔터는 열리면 지나갈 수 있으므로 배경과 셔터의 장애물을 매 프레임 합침
    obstacles = [shutter.get_obstacle()]
    game_world.obstacles = background.get_obstacles() + [o for o in obstacles if o]


def obstacle_bbs():
    return [bb for bb, _, _ in game_world.obstacles]


def init():
    global background, shutter, kai, hud
    width, height = get_canvas_width(), get_canvas_height()
    background = Background(width, height, CIRCUIT_IMAGE, None, CIRCUIT_OBSTACLES)
    shutter = Shutter(background, SHUTTER_BOX)
    update_obstacles()
    game_world.hittables = []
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
    shutter.update(frame_time)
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
    shutter.draw()  # 셔터 (배경 그림의 일부라서 배경 바로 위에 그림)
    kai.draw()
    game_world.draw()
    hud.draw(kai.active_elements())
    if show_bbs:
        for bb in obstacle_bbs():
            draw_bb(bb)
        draw_bb(kai.get_bb())
