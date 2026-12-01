import importlib
import json
import os

import notice
import science_book
import sound

# 게임 저장과 설정 저장 (JSON 파일, 게임 폴더에 만듦)
#   save_data.json: 저장한 방(모드), 카이의 HP/에너지/얻은 초능력, 발견한 과학 노트
#     이어하기를 하면 저장한 방의 처음부터, 저장할 때의 카이 상태로 시작함
#   settings.json: 배경음악/효과음 크기 (설정 창을 닫을 때마다 저장하고, 게임을 켜면 불러옴)
SAVE_PATH = 'save_data.json'
SETTINGS_PATH = 'settings.json'
SAVE_VERSION = 1


class SavedKai:
    """저장한 카이 상태: 각 모드의 carry_over(kai)가 읽는 값만 가짐"""

    def __init__(self, data):
        self.hp = data['hp']
        self.energy = data['energy']
        self.water_unlocked = data['water_unlocked']
        self.electric_unlocked = data['electric_unlocked']


def read_json(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_json(path, data):
    try:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except OSError:
        return False


# ---------------- 게임 저장 ----------------
def has_save():
    data = read_json(SAVE_PATH)
    return bool(data) and data.get('version') == SAVE_VERSION


def save_game(mode):
    """mode(지금 게임 화면)와 그 안의 카이 상태를 저장"""
    kai = mode.kai
    data = {
        'version': SAVE_VERSION,
        'mode': mode.__name__,
        'hp': kai.hp,
        'energy': kai.energy,
        'water_unlocked': kai.water_unlocked,
        'electric_unlocked': kai.electric_unlocked,
        'science_seen': sorted(notice.science_seen),
        'science_pages': list(science_book.unlocked),
    }
    return write_json(SAVE_PATH, data)


def load_game():
    """저장한 내용을 되살리고, 이어서 시작할 모드를 돌려줌 (저장이 없으면 None)"""
    if not has_save():
        return None
    data = read_json(SAVE_PATH)
    try:
        mode = importlib.import_module(data['mode'])
    except ImportError:
        return None
    reset_progress()
    notice.science_seen.update(data.get('science_seen', []))
    science_book.unlocked.extend(data.get('science_pages', []))
    if hasattr(mode, 'carry_over'):
        mode.carry_over(SavedKai(data))  # 첫 방(감방)은 넘겨받을 상태가 없음
    return mode


def reset_progress():
    """새 게임: 발견한 과학 노트와 기다리던 과학 노트 안내를 지움"""
    notice.science_seen.clear()
    notice.science_pending.clear()
    science_book.unlocked.clear()
    science_book.newest = None
    science_book.spread = 0


# ---------------- 설정 ----------------
def load_settings():
    data = read_json(SETTINGS_PATH) or {}
    sound.set_music_volume(data.get('music_volume', 1.0))
    sound.set_sfx_volume(data.get('sfx_volume', 1.0))


def save_settings():
    write_json(SETTINGS_PATH, {'music_volume': sound.music_volume, 'sfx_volume': sound.sfx_volume})
