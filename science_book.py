from pico2d import *

from science_notes import SCIENCE_PAGES, PAGE_COUNT, PAGE_STAGES

# 과학 노트 공책: 게임 중 오른쪽 위 버튼(또는 N 키)으로 열어, 지금까지 발견한 과학 현상 페이지를 봄
#   과학 노트 안내창(초록색)이 나온 반응은 페이지가 하나씩 채워지고, 아직 못 찾은 페이지는 'No.??'로 보임
#   새 페이지가 생기면 버튼에 '!'가 붙고, 공책을 열면 새 페이지가 있는 쪽이 펼쳐짐
#   공책이 열려 있는 동안 게임은 멈춤 (game_framework가 모드의 update를 부르지 않음)
#
# parts_all.png: 공책(0,0)-(889,682, 그림자 포함), 오른쪽 위 '과학 노트' 제목 탭(889,0)-(1160,56),
#   스테이지 탭 1~3: 어두운 탭(888~906) / 밝은 탭(912~936), 세로로 70px씩 (56~266)
# pages_all.png: 페이지 400x608, 11열 x 2행. 0~8열 No.01~09, 9열 'No.??'(아직 발견하지 못함),
#   10열 '- 계속 -'(페이지 수가 홀수라 마지막 쪽의 빈 오른쪽 페이지)
#   위 행은 왼쪽 페이지(오른쪽 가장자리에 그림자), 아래 행은 오른쪽 페이지(왼쪽 가장자리에 그림자)
# buttons_all.png: 공책 버튼 64x64 4개(보통/올림/누름/새 페이지 '!'), 닫기 40x40 3개(보통/올림/누름),
#   왼쪽/오른쪽 화살표 52x32 4개씩(보통/올림/누름/못 누름)
PARTS_IMAGE = 'sprite_sheet/sprit_sheet_object/parts_all.png'
PAGES_IMAGE = 'sprite_sheet/sprit_sheet_object/pages_all.png'
BUTTONS_IMAGE = 'sprite_sheet/sprit_sheet_object/buttons_all.png'

# 그림 안의 자리: (left, top, right, bottom), 위에서부터의 픽셀 좌표
BOOK_CLIP = (0, 0, 889, 682)
TITLE_CLIP = (889, 0, 1160, 56)
TAB_DIM_X, TAB_DIM_W = 888, 18
TAB_LIT_X, TAB_LIT_W = 912, 24
TAB_TOP, TAB_HEIGHT = 56, 70
PAGE_W, PAGE_H = 400, 608
UNKNOWN_PAGE_COL = 9
BLANK_PAGE_COL = 10
BOOK_BUTTON = (0, 0, 64)        # (left, top, 크기): 4프레임이 가로로
CLOSE_BUTTON = (0, 64, 40)      # 3프레임
LEFT_ARROW = (0, 104, 52, 32)   # (left, top, 너비, 높이): 4프레임
RIGHT_ARROW = (0, 136, 52, 32)
NORMAL, HOVER, PRESSED, DISABLED = 0, 1, 2, 3
NEW_BADGE = 3                   # 공책 버튼의 '!' 프레임

# 화면 배치: parts_all.png를 그대로 펼친 모양을 화면 가운데에 놓음 (공책 왼쪽 위가 (BOOK_X, BOOK_Y))
SHEET_W, SHEET_H = 1160, 682
BOOK_X, BOOK_Y = 60, 19         # 화면 왼쪽 위에서 (위에서부터의 픽셀)
LEFT_PAGE_POS = (30, 33)        # 공책 안 왼쪽/오른쪽 페이지의 왼쪽 위
RIGHT_PAGE_POS = (450, 33)
LEFT_ARROW_POS = (95, 657)      # 공책 아래 테두리 위 화살표 가운데
RIGHT_ARROW_POS = (785, 657)
CLOSE_POS = (1132, 84)          # 제목 탭 아래 닫기 버튼 가운데
BUTTON_MARGIN = 10              # 화면 오른쪽 위 구석에서 공책 버튼까지
DIM_ALPHA = 170                 # 공책 뒤 게임 화면을 어둡게

parts = pages = buttons = None
unlocked = []       # 발견한 페이지 번호 (발견한 차례대로)
newest = None       # 아직 보지 않은 새 페이지 중 마지막 것, 없으면 None
is_open = False
spread = 0          # 펼친 쪽: 0이면 1~2쪽, 1이면 3~4쪽 ...
hover = None        # 마우스가 올라가 있는 버튼 이름
pressed = None      # 마우스로 누르고 있는 버튼 이름


def load():
    global parts, pages, buttons
    if parts is None:
        parts = load_image(PARTS_IMAGE)
        pages = load_image(PAGES_IMAGE)
        buttons = load_image(BUTTONS_IMAGE)


def unlock(key):
    """key 반응의 과학 노트 안내창이 나왔을 때 부름: 그 페이지를 채우고 버튼에 '!'를 붙임"""
    global newest
    page = SCIENCE_PAGES.get(key)
    if page is None or page in unlocked:
        return
    unlocked.append(page)
    newest = page


def spread_count():
    return (PAGE_COUNT + 1) // 2


# ---------------- 자리 계산 (화면 좌표, 아래쪽이 원점) ----------------
def canvas_box(left, top, width, height):
    """공책 그림 기준 (left, top)에서 width x height인 칸의 화면 박스 (left, bottom, right, top)"""
    h = get_canvas_height()
    return (BOOK_X + left, h - (BOOK_Y + top + height), BOOK_X + left + width, h - (BOOK_Y + top))


def centered_box(center, width, height):
    cx, cy = center
    return canvas_box(cx - width / 2, cy - height / 2, width, height)


def book_button_box():
    size = BOOK_BUTTON[2]
    w, h = get_canvas_width(), get_canvas_height()
    return (w - BUTTON_MARGIN - size, h - BUTTON_MARGIN - size, w - BUTTON_MARGIN, h - BUTTON_MARGIN)


def tab_box(stage):
    return canvas_box(TAB_DIM_X, TAB_TOP + (stage - 1) * TAB_HEIGHT, TAB_LIT_W, TAB_HEIGHT)


def open_boxes():
    """공책이 열려 있을 때 누를 수 있는 것들: 이름 -> 화면 박스"""
    boxes = {'close': centered_box(CLOSE_POS, CLOSE_BUTTON[2], CLOSE_BUTTON[2]),
             'left': centered_box(LEFT_ARROW_POS, LEFT_ARROW[2], LEFT_ARROW[3]),
             'right': centered_box(RIGHT_ARROW_POS, RIGHT_ARROW[2], RIGHT_ARROW[3])}
    for stage in (1, 2, 3):
        boxes[f'tab{stage}'] = tab_box(stage)
    return boxes


def contains(box, x, y):
    left, bottom, right, top = box
    return left <= x < right and bottom <= y < top


# ---------------- 열고 닫기, 넘기기 ----------------
def open_book():
    global is_open, spread, newest, pressed
    is_open = True
    pressed = None
    if newest is not None:
        spread = newest // 2  # 새 페이지가 있는 쪽을 펼침
        newest = None


def close_book():
    global is_open, pressed
    is_open = False
    pressed = None


def can_turn(step):
    return 0 <= spread + step < spread_count()


def turn(step):
    global spread
    if can_turn(step):
        spread += step


def current_stage():
    # 펼친 쪽의 오른쪽 페이지(없으면 왼쪽)의 스테이지: 2스테이지와 3스테이지가 한 쪽에 같이 있으면 3
    right = spread * 2 + 1
    return PAGE_STAGES[right] if right < PAGE_COUNT else PAGE_STAGES[spread * 2]


def go_to_stage(stage):
    global spread
    spread = PAGE_STAGES.index(stage) // 2


def press(name):
    if name == 'book':
        open_book()
    elif name == 'close':
        close_book()
    elif name == 'left':
        turn(-1)
    elif name == 'right':
        turn(1)
    elif name.startswith('tab'):
        go_to_stage(int(name[3:]))


def button_at(x, y):
    if not is_open:
        return 'book' if contains(book_button_box(), x, y) else None
    for name, box in open_boxes().items():
        if contains(box, x, y):
            if name in ('left', 'right') and not can_turn(-1 if name == 'left' else 1):
                return None
            return name
    return None


def handle_events(events):
    """과학 노트가 가져갈 입력을 처리하고, 남은 입력(게임이 처리할 것)을 돌려줌.
    공책이 열려 있으면 창 닫기(SDL_QUIT) 말고는 모두 가져감"""
    global hover, pressed
    remaining = []
    for event in events:
        if event.type == SDL_QUIT:
            remaining.append(event)
            continue
        if event.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDL_MOUSEBUTTONUP):
            x, y = event.x, get_canvas_height() - 1 - event.y
            name = button_at(x, y)
            if event.type == SDL_MOUSEMOTION:
                hover = name
            elif event.button == SDL_BUTTON_LEFT and event.type == SDL_MOUSEBUTTONDOWN and name:
                pressed = name
                continue  # 버튼을 누른 클릭은 게임(공격)으로 넘기지 않음
            elif event.button == SDL_BUTTON_LEFT and event.type == SDL_MOUSEBUTTONUP and pressed:
                if name == pressed:
                    press(name)
                pressed = None
                continue
        elif event.type == SDL_KEYDOWN and event.key == SDLK_n:
            close_book() if is_open else open_book()
            continue
        elif is_open and event.type == SDL_KEYDOWN and event.key == SDLK_ESCAPE:
            close_book()
            continue
        if not is_open:
            remaining.append(event)
    return remaining


# ---------------- 그리기 ----------------
def draw_clip(image, left, top, width, height, box):
    # 그림의 (left, top)에서 width x height를 화면 박스 box에 그림 (pico2d는 아래쪽이 원점)
    l, b, r, t = box
    image.clip_draw(int(left), int(image.h - top - height), int(width), int(height),
                    (l + r) / 2, (b + t) / 2, r - l, t - b)


def button_frame(name, disabled=False):
    if disabled:
        return DISABLED
    if pressed == name and hover == name:
        return PRESSED
    return HOVER if hover == name else NORMAL


def draw_book_button():
    load()
    left, top, size = BOOK_BUTTON
    frame = NEW_BADGE if newest is not None and hover != 'book' else button_frame('book')
    draw_clip(buttons, left + frame * size, top, size, size, book_button_box())


def draw_page(page, pos, row):
    if page >= PAGE_COUNT:
        col = BLANK_PAGE_COL
    else:
        col = page if page in unlocked else UNKNOWN_PAGE_COL
    draw_clip(pages, col * PAGE_W, row * PAGE_H, PAGE_W, PAGE_H, canvas_box(*pos, PAGE_W, PAGE_H))


def draw_open_book():
    load()
    draw_rectangle(0, 0, get_canvas_width(), get_canvas_height(), 0, 0, 0, DIM_ALPHA, filled=True)
    l, t, r, b = BOOK_CLIP
    draw_clip(parts, l, t, r - l, b - t, canvas_box(l, t, r - l, b - t))
    l, t, r, b = TITLE_CLIP
    draw_clip(parts, l, t, r - l, b - t, canvas_box(l, t, r - l, b - t))
    # 스테이지 탭: 지금 펼친 쪽의 스테이지는 밝고 길게 튀어나옴
    for stage in (1, 2, 3):
        y = TAB_TOP + (stage - 1) * TAB_HEIGHT
        lit = stage == current_stage() or hover == f'tab{stage}'
        x, w = (TAB_LIT_X, TAB_LIT_W) if lit else (TAB_DIM_X, TAB_DIM_W)
        draw_clip(parts, x, y, w, TAB_HEIGHT, canvas_box(TAB_DIM_X, y, w, TAB_HEIGHT))
    draw_page(spread * 2, LEFT_PAGE_POS, 0)
    draw_page(spread * 2 + 1, RIGHT_PAGE_POS, 1)
    # 닫기, 화살표
    left, top, size = CLOSE_BUTTON
    draw_clip(buttons, left + button_frame('close') * size, top, size, size, open_boxes()['close'])
    for name, (left, top, w, h), step in (('left', LEFT_ARROW, -1), ('right', RIGHT_ARROW, 1)):
        frame = button_frame(name, not can_turn(step))
        draw_clip(buttons, left + frame * w, top, w, h, open_boxes()[name])


def draw():
    if is_open:
        draw_open_book()
    else:
        draw_book_button()
