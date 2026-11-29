"""Parse WebVTT caption files into transcript segments."""

import re

_TIME = re.compile(r'(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{3})')
_TAG = re.compile(r'<[^>]+>')


def _seconds(stamp: str) -> float:
    m = _TIME.search(stamp)
    if not m:
        return 0.0
    h, mi, s, ms = m.groups()
    return int(h or 0) * 3600 + int(mi) * 60 + int(s) + int(ms) / 1000


def parse_vtt(text: str) -> list[dict]:
    segments: list[dict] = []
    for block in re.split(r'\n\s*\n', text.replace('\r\n', '\n')):
        lines = [l for l in block.strip().split('\n') if l.strip()]
        timing = next((i for i, l in enumerate(lines) if '-->' in l), None)
        if timing is None:
            continue
        start, _, end = lines[timing].partition('-->')
        words = ' '.join(_TAG.sub('', l).strip() for l in lines[timing + 1:]).strip()
        if not words:
            continue
        # Rolling captions repeat the previous line; keep each sentence once.
        if segments and segments[-1]['text'] == words:
            segments[-1]['end'] = round(_seconds(end), 2)
            continue
        segments.append({'start': round(_seconds(start), 2), 'end': round(_seconds(end), 2), 'text': words})
    return segments
