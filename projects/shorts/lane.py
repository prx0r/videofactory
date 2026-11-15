"""Shorts lane plugin: 54 short-form cuts under projects/shorts/storyboards.

Shorts use their own schema (hook/parts/emblem/audio_voices), not the chapter
blocks schema, so the chapter audio builders do not consume them. This plugin
only teaches the generic factory tools to resolve and list the lane without
erroring (projects/units/projects listing). Unit ids are the full stems, e.g.
`shorts_granny_apavarga`.
"""
import os

NAME = 'shorts'
LANE_ROOT = ('projects', 'shorts')


def _storyboard_dir(repo):
    return os.path.join(repo, *LANE_ROOT, 'storyboards')


def match(sb_path):
    p = sb_path.replace('\\', '/')
    return '/projects/shorts/storyboards/' in p and \
        os.path.basename(p).startswith('shorts_') and p.endswith('.json')


def unit_id(sb_path):
    base = os.path.basename(sb_path)
    if base.startswith('storyboard_'):
        base = base[len('storyboard_'):]
    return os.path.splitext(base)[0]


def paths(repo, unit):
    d = _storyboard_dir(repo)
    name = os.path.basename(str(unit))
    f = os.path.join(d, name + '.json')
    return {
        'lane': 'shorts',
        'ch': name,
        'glossary': os.path.join(repo, *LANE_ROOT, 'glossary.json'),
        'verse': os.path.join(repo, *LANE_ROOT, 'verse_gloss.json'),
        'assets': os.path.join(repo, *LANE_ROOT, 'assets'),
        'thumbbox': (1080, 1920),
        'numeral': False,
        'art_center': True,
        'drops': os.path.join(repo, *LANE_ROOT, 'drops.json'),
        'storyboards': [f] if os.path.exists(f) else [],
    }


def thumbnail_for(unit):
    return 'series.png'


def numeral_for(unit):
    return False


def title_for(blocks, glossary=None):
    return None


def header(blocks, glossary=None):
    return None
