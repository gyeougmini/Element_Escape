from pico2d import *
from pico2d import pico2d as pico2d_core  # SDL renderer에 접근하기 위해 사용
from sdl2 import SDL_SetRenderDrawBlendMode, SDL_BLENDMODE_BLEND

import save_data
import science_book
import settings_menu
import sound
from dialogue import FONT_PATH
from electric import ElectricBall
from fire import Fireball
from water import WaterBall

# 화면(모드) 전환을 관리: 각 모드는 init, finish, handle_events, update(frame_time), draw 를 가짐
# 모드의 draw는 그리기만 하고, clear_canvas/update_canvas는 여기서 호출

FADE_TIME = 0.5  # 페이드 아웃/인 각각의 시간(초)

running = False
current_mode = None
mode_changed = False

# 페이드 전환: None -> 'out'(검게 어두워짐) -> 모드 전환 -> 'in'(검은 화면에서 밝아짐) -> None
fade_state = None
fade_time = 0.0
next_mode = None

# 디버깅용: 게임 화면에서 F1을 누르면 카이의 불/물/전기 공격력이 DEBUG_DAMAGE가 됨 (다시 누르면 원래대로)
#   F1은 각 모드의 충돌 박스 표시도 함께 켜고 끔
DEBUG_DAMAGE = 100
NORMAL_DAMAGES = {cls: cls.DAMAGE for cls in (Fireball, WaterBall, ElectricBall)}
debug_power = False
debug_font = None

# 게임 오버: 카이의 HP가 0이 되면 게임을 멈추고 카이가 기절하는 모습을 GAME_OVER_DELAY 동안 보여 준 뒤
#   다시 감방에 갇힌 화면(captured_mode)으로 넘어가고, 그 화면이 끝나면 타이틀로 돌아감
GAME_OVER_DELAY = 2.2
game_over_time = None  # 카이가 기절한 뒤 흐른 시간, 기절하지 않았으면 None

pending_events = []  # 이번 프레임에 모드가 처리할 입력 (take_events로 가져감)


def change_mode(mode):
    global current_mode, mode_changed, game_over_time
    game_over_time = None
    science_book.close_book()
    sound.play_music_for(mode)  # 새 화면의 배경음악 (같은 곡이면 이어서)
    if current_mode:
        current_mode.finish()
    current_mode = mode
    current_mode.init()
    mode_changed = True


def fade_to(mode):
    """화면을 검게 어둡게 한 뒤 모드를 바꾸고, 새 모드를 검은 화면에서 밝아지게 보여줌"""
    global fade_state, fade_time, next_mode
    if fade_state == 'out':
        return  # 이미 전환 중
    fade_state, fade_time, next_mode = 'out', 0.0, mode
    sound.fade_out_music_for(mode)  # 화면이 어두워지는 동안 곡이 바뀌면 지금 곡을 줄임


def quit():
    global running
    running = False


def toggle_debug_power():
    global debug_power
    debug_power = not debug_power
    for cls, damage in NORMAL_DAMAGES.items():
        cls.DAMAGE = DEBUG_DAMAGE if debug_power else damage


def draw_debug_power():
    global debug_font
    if not debug_power:
        return
    if debug_font is None:
        debug_font = load_font(FONT_PATH, 16)
    debug_font.draw(80, get_canvas_height() - 14, f'[F1 디버그] 공격력 {DEBUG_DAMAGE}', (255, 90, 90))


def take_events():
    """이번 프레임의 입력을 가져감. 모드는 pico2d의 get_events 대신 이것을 씀
    (과학 노트처럼 모드보다 먼저 입력을 받는 것이 가져간 입력은 빠져 있음)"""
    global pending_events
    events, pending_events = pending_events, []
    return events


def science_book_available():
    # 카이가 있는 게임 화면에서만 과학 노트와 설정 버튼을 쓸 수 있음 (타이틀, 인트로에서는 버튼도 안 보임)
    return hasattr(current_mode, 'kai') and fade_state is None


def save_and_quit():
    """설정 창의 '저장하고 메뉴로': 지금 방과 카이 상태를 저장하고 타이틀로 돌아감"""
    save_data.save_game(current_mode)
    import title_mode  # 순환 import를 피해 여기서 불러옴
    fade_to(title_mode)


settings_menu.on_save_and_quit = save_and_quit


def update_game_over(frame_time):
    """카이가 기절했는지 보고, 기절했으면 기절 모습만 움직이며 True (게임은 멈춤)"""
    global game_over_time
    if not hasattr(current_mode, 'kai'):
        return False
    kai = current_mode.kai
    if game_over_time is None:
        if not kai.is_fainted():
            return False
        game_over_time = 0.0
        kai.stop()
        science_book.close_book()
        settings_menu.is_open = False
    game_over_time += frame_time
    kai.update_faint(frame_time)
    if game_over_time >= GAME_OVER_DELAY and fade_state is None:
        import captured_mode  # 순환 import를 피해 여기서 불러옴
        fade_to(captured_mode)
    return True


def is_paused():
    # 과학 노트나 설정 창을 보는 동안 게임은 멈춤
    return science_book.is_open or settings_menu.is_open


def handle_events():
    global pending_events
    if fade_state == 'out':
        # 다른 화면으로 넘어가는 중에는 입력을 받지 않음 (창 닫기만 처리)
        for event in get_events():
            if event.type == SDL_QUIT:
                quit()
        return
    pending_events = get_events()
    if game_over_time is not None:
        # 기절한 뒤에는 입력을 받지 않음 (창 닫기만 처리)
        if any(event.type == SDL_QUIT for event in pending_events):
            quit()
        pending_events = []
        return
    if settings_menu.is_open:
        # 설정 창이 열려 있는 동안 게임(또는 타이틀)은 입력을 받지 않음 (창 닫기만 처리)
        pending_events = settings_menu.handle_open_events(pending_events)
        if any(event.type == SDL_QUIT for event in pending_events):
            quit()
        pending_events = []
        return
    if science_book_available():
        was_open = science_book.is_open
        pending_events = science_book.handle_events(pending_events)
        if science_book.is_open and not was_open:
            current_mode.kai.stop()  # 눌려 있던 방향키를 잊음 (공책을 닫았을 때 혼자 걸어가지 않도록)
    if science_book.is_open:
        # 공책이 열려 있는 동안 게임은 입력을 받지 않음 (창 닫기만 처리)
        if any(event.type == SDL_QUIT for event in pending_events):
            quit()
        pending_events = []
        return
    if science_book_available():
        # 왼쪽 위 설정 버튼이나 ESC로 설정 창을 엶 (게임 화면의 ESC는 더 이상 타이틀로 바로 가지 않음)
        pending_events = settings_menu.handle_closed_events(pending_events)
        if settings_menu.is_open:
            current_mode.kai.stop()  # 눌려 있던 방향키를 잊음
            pending_events = []
            return
    if hasattr(current_mode, 'kai') and any(event.type == SDL_KEYDOWN and event.key == SDLK_F1
                                            for event in pending_events):
        toggle_debug_power()  # 모드도 F1을 받아 충돌 박스 표시를 켜고 끔
    current_mode.handle_events()


def update_fade(frame_time):
    global fade_state, fade_time, next_mode
    if fade_state is None:
        return
    fade_time += frame_time
    if fade_time < FADE_TIME:
        return
    if fade_state == 'out':
        change_mode(next_mode)
        fade_state, fade_time, next_mode = 'in', 0.0, None
    else:
        fade_state = None


def draw_fade():
    if fade_state is None:
        return
    progress = min(fade_time / FADE_TIME, 1.0)
    alpha = progress if fade_state == 'out' else 1.0 - progress
    draw_rectangle(0, 0, get_canvas_width(), get_canvas_height(),
                   0, 0, 0, int(alpha * 255), filled=True)


def run(start_mode):
    global running, mode_changed
    running = True
    # pico2d는 기본적으로 반투명 사각형을 그리지 않으므로 알파 블렌딩을 켬
    SDL_SetRenderDrawBlendMode(pico2d_core.renderer, SDL_BLENDMODE_BLEND)
    save_data.load_settings()  # 지난번에 정한 소리 크기
    change_mode(start_mode)
    last_time = get_time()
    while running:
        handle_events()
        now = get_time()
        frame_time = now - last_time
        last_time = now
        update_fade(frame_time)
        if mode_changed:
            # 모드를 바꾸며 이미지를 불러오는 데 걸린 시간이 첫 프레임에 몰리지 않도록 시간 초기화
            mode_changed = False
            last_time = get_time()
            frame_time = 0.0
        fainting = update_game_over(frame_time)
        if not is_paused() and not fainting:
            current_mode.update(frame_time)  # 과학 노트나 설정 창을 보는 동안 게임은 멈춤
        settings_menu.update(frame_time)
        clear_canvas()
        current_mode.draw()
        if science_book_available():
            science_book.draw()
            settings_menu.draw_gear()
            draw_debug_power()
        if settings_menu.is_open:
            settings_menu.draw_panel()
        draw_fade()
        update_canvas()
        delay(0.01)
    current_mode.finish()
