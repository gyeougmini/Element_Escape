import time

from pico2d import load_wav
from sdl2.sdlmixer import Mix_AllocateChannels

# 효과음: sound/ 폴더의 wav를 이름으로 불러 재생 (처음 재생할 때 한 번만 불러옴)
#   sound.play('fire_shot') 처럼 부름. 소리 파일이 없거나 오디오 장치가 없어도 게임은 그대로 진행됨
SOUND_DIR = 'sound/'
CHANNELS = 32            # 동시에 날 수 있는 소리 수 (SDL_mixer 기본은 8)
MIN_INTERVAL = 0.06      # 같은 소리를 이 시간(초) 안에 또 부르면 무시 (연쇄 감전처럼 한꺼번에 겹칠 때)

# 소리별 크기 (0~128)
VOLUMES = {
    # 카이의 공격
    'fire_shot': 70, 'water_shot': 70, 'electric_shot': 64,
    # 맞음
    'enemy_hit': 80, 'kai_hurt': 96,
    # 카이의 발소리 (왼발 / 오른발)
    'footstep_1': 36, 'footstep_2': 36,
    # 적의 공격
    'enemy_smash': 96, 'laser': 64,
    # 몬스터별 맞음 / 공격
    'rat_hurt': 60, 'rat_attack': 64,
    'armored_rat_hurt': 72, 'armored_rat_attack': 72,
    'bat_hurt': 56, 'bat_attack': 64,
    'brute_hurt': 96, 'brute_attack': 100,
    'drone_hurt': 64,
    'turret_hurt': 72, 'turret_fire': 72,
    'kingrat_hurt': 100, 'kingrat_attack': 100, 'kingrat_spit': 80,
    'warden_hurt': 80, 'warden_attack': 96,
    'aegis_hurt': 80,
    # 정전
    'blackout': 110,
    # 원소 반응
    'box_burn': 80, 'ice_melt': 90, 'steam_explosion': 100, 'ion_shock': 90, 'plasma': 118, 'quench': 96,
}

sounds = {}        # 이름 -> Wav (불러오지 못했으면 None)
last_played = {}   # 이름 -> 마지막으로 재생한 시각
ready = False


def load(name):
    global ready
    if not ready:
        ready = True
        try:
            Mix_AllocateChannels(CHANNELS)
        except Exception:
            pass
    if name not in sounds:
        try:
            wav = load_wav(SOUND_DIR + name + '.wav')
            wav.set_volume(VOLUMES.get(name, 80))
        except Exception:
            wav = None  # 소리를 못 불러와도 게임은 계속
        sounds[name] = wav
    return sounds[name]


def play_hurt(target):
    """target이 공격에 맞았을 때 그 몬스터의 소리 (클래스의 HURT_SOUND, 없으면 소리 없음)"""
    name = getattr(target, 'HURT_SOUND', None)
    if name:
        play(name)


def play(name):
    now = time.time()
    if now - last_played.get(name, -1.0) < MIN_INTERVAL:
        return
    last_played[name] = now
    wav = load(name)
    if wav:
        wav.play()
