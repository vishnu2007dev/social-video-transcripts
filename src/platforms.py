"""Recognise which platform a video link belongs to and tidy platform quirks."""

import re
from urllib.parse import urlparse

_HOSTS = {
    'facebook': ('facebook.com', 'fb.watch', 'fb.com'),
    'x': ('x.com', 'twitter.com'),
    'linkedin': ('linkedin.com', 'lnkd.in'),
    'tiktok': ('tiktok.com',),
    'reddit': ('reddit.com', 'redd.it'),
    'vimeo': ('vimeo.com',),
    'instagram': ('instagram.com',),
    'youtube': ('youtube.com', 'youtu.be'),
}


def detect_platform(url: str) -> str:
    host = (urlparse(url).hostname or '').lower()
    for name, domains in _HOSTS.items():
        if any(host == d or host.endswith('.' + d) for d in domains):
            return name
    return 'other'


def normalize_url(raw: str) -> str | None:
    """Return a usable http(s) link, or None if the input is not one."""
    url = (raw or '').strip()
    if not url:
        return None
    if not re.match(r'^https?://', url, re.I):
        url = 'https://' + url
    parsed = urlparse(url)
    if not parsed.hostname or '.' not in parsed.hostname:
        return None
    return url


# Facebook prefixes titles with engagement counts, for example
# "1.4M views · 10K reactions | She looked shocked". Keep the real title.
_FB_PREFIX = re.compile(r'^\s*[\d.,]+[KMB]?\s+views?\s*·\s*[\d.,]+[KMB]?\s+reactions?\s*\|\s*', re.I)


_LI_SUFFIX = re.compile(r'\s*\|\s*([^|]+?)(?:\s*\|\s*([\d,]+)\s+comments?)?\s*$', re.I)


def clean_title(title: str | None, platform: str, author: str | None = None) -> dict:
    """Return the readable title, plus author and comment count when the
    platform only puts them inside the title (Facebook, LinkedIn)."""
    out: dict = {'title': None, 'author': None, 'commentCount': None}
    if not title:
        return out
    if platform == 'facebook':
        title = _FB_PREFIX.sub('', title)
        if author and title.endswith(f' | {author}'):
            title = title[: -len(author) - 3]
    elif platform == 'linkedin':
        m = _LI_SUFFIX.search(title)
        if m:
            out['author'] = m.group(1).strip()
            if m.group(2):
                out['commentCount'] = int(m.group(2).replace(',', ''))
            title = title[: m.start()]
    out['title'] = title.strip() or None
    return out


_FRIENDLY = (
    ('no video found', 'No public video at this link. It may be private, deleted, or only visible when logged in.'),
    ('login', 'This video is only visible when logged in, so it cannot be read.'),
    ('private', 'This video is private.'),
    ('unsupported url', 'This link is not a supported video page.'),
    ('unable to extract video', 'No video found in this post.'),
)


def friendly_error(message: str) -> str:
    low = message.lower()
    for needle, text in _FRIENDLY:
        if needle in low:
            return text
    # Drop yt-dlp's "[site] id: " prefix and its troubleshooting advice.
    message = re.sub(r'^\[[^\]]+\]\s*[^:]*:\s*', '', message)
    return re.split(r'\. (?:Check|Use|See|Please)\b', message)[0].strip()[:200]
