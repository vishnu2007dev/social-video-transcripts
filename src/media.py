"""Read video metadata, captions and audio with yt-dlp.

yt-dlp runs as a subprocess so that, if a platform changes and the
bundled version breaks, the run can install the newest release and retry
without restarting.
"""

import glob
import json
import logging
import os
import subprocess
import sys

log = logging.getLogger(__name__)

_UPGRADE_DIR = '/tmp/yt-dlp-latest'
_upgraded = False

# Errors that a newer yt-dlp will not fix: the video itself is unavailable.
_PERMANENT = (
    'private', 'login', 'log in', 'not available', 'unavailable', 'removed', 'no video',
    'deleted', 'does not exist', '404', 'unsupported url', 'age-restricted',
)


class MediaError(Exception):
    pass


def _env() -> dict:
    env = dict(os.environ)
    if _upgraded:
        env['PYTHONPATH'] = _UPGRADE_DIR + os.pathsep + env.get('PYTHONPATH', '')
    return env


def _upgrade() -> bool:
    global _upgraded
    if _upgraded:
        return False
    log.warning('yt-dlp failed; installing the newest release and retrying once.')
    r = subprocess.run(
        [sys.executable, '-m', 'pip', 'install', '--quiet', '--upgrade', '--target', _UPGRADE_DIR, 'yt-dlp'],
        capture_output=True, text=True, timeout=180,
    )
    _upgraded = r.returncode == 0
    return _upgraded


def _run(args: list[str], timeout: int) -> subprocess.CompletedProcess:
    cmd = [sys.executable, '-m', 'yt_dlp', '--no-playlist', '--no-warnings', '--socket-timeout', '30', *args]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=_env())
    if r.returncode != 0:
        err = (r.stderr or '').strip().splitlines()
        message = err[-1] if err else 'download failed'
        message = message.replace('\x1b[0;31m', '').replace('\x1b[0m', '').replace('ERROR: ', '')
        if not any(p in message.lower() for p in _PERMANENT) and _upgrade():
            return _run(args, timeout)
        raise MediaError(message[:300])
    return r


def fetch_info(url: str) -> dict:
    return json.loads(_run(['-J', url], timeout=120).stdout)


def caption_languages(info: dict) -> list[str]:
    """Languages with human or platform captions (not machine translations)."""
    return [lang for lang, tracks in (info.get('subtitles') or {}).items()
            if lang != 'live_chat' and any(t.get('ext') == 'vtt' or t.get('url') for t in tracks)]


def pick_caption_language(available: list[str], wanted: str | None) -> str | None:
    if not available:
        return None
    if wanted:
        for lang in available:
            if lang.lower().split('-')[0] == wanted.lower():
                return lang
        return None
    return available[0]


def download_captions(url: str, lang: str, workdir: str) -> str | None:
    _run(['--skip-download', '--write-subs', '--sub-langs', lang, '--sub-format', 'vtt/best',
          '--convert-subs', 'vtt', '-o', os.path.join(workdir, 'captions.%(ext)s'), url], timeout=120)
    files = glob.glob(os.path.join(workdir, 'captions*.vtt'))
    if not files:
        return None
    with open(files[0], encoding='utf-8', errors='ignore') as f:
        return f.read()


def download_audio(url: str, workdir: str, max_seconds: int) -> str:
    # "worst" is the smallest file that still has sound (X serves no
    # audio-only stream). The section cap stops a video whose length the
    # platform did not report from filling the disk.
    _run(['-f', 'bestaudio/worst', '--download-sections', f'*0-{max_seconds}', '--max-filesize', '400M',
          '-x', '--audio-format', 'mp3', '--audio-quality', '64K',
          '-o', os.path.join(workdir, 'audio.%(ext)s'), url], timeout=900)
    files = glob.glob(os.path.join(workdir, 'audio.mp3'))
    if not files:
        raise MediaError('no audio track found')
    return files[0]
