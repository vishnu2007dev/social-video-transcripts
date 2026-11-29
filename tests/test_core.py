from src.captions import parse_vtt
from src.media import pick_caption_language
from src.platforms import clean_title, detect_platform, friendly_error, normalize_url
from src.pricing import extra_minutes, high_accuracy_minutes, started_minutes


def test_detect_platform():
    assert detect_platform('https://www.facebook.com/reel/1507722747521363/') == 'facebook'
    assert detect_platform('https://fb.watch/abc/') == 'facebook'
    assert detect_platform('https://m.facebook.com/watch?v=1') == 'facebook'
    assert detect_platform('https://x.com/SpaceX/status/1') == 'x'
    assert detect_platform('https://mobile.twitter.com/a/status/1') == 'x'
    assert detect_platform('https://www.linkedin.com/posts/a-b-activity-1') == 'linkedin'
    assert detect_platform('https://notfacebook.com/x') == 'other'


def test_normalize_url():
    assert normalize_url(' x.com/a/status/1 ') == 'https://x.com/a/status/1'
    assert normalize_url('http://fb.watch/x') == 'http://fb.watch/x'
    assert normalize_url('hello') is None
    assert normalize_url('') is None


def test_clean_titles():
    assert clean_title('1.4M views · 10K reactions | She looked shocked | Lucas Ritter', 'facebook', 'Lucas Ritter')['title'] == 'She looked shocked'
    assert clean_title('33K views · 330 reactions | How to find a song', 'facebook')['title'] == 'How to find a song'
    assert clean_title('SpaceX - Liftoff', 'x')['title'] == 'SpaceX - Liftoff'
    assert clean_title(None, 'x')['title'] is None
    li = clean_title('Excited about Mistral! | Satya Nadella | 1,074 comments', 'linkedin')
    assert li == {'title': 'Excited about Mistral!', 'author': 'Satya Nadella', 'commentCount': 1074}


def test_friendly_errors():
    raw = '[facebook] 919167106838854: No video found. Check if this post is accessible in your browser'
    assert friendly_error(raw).startswith('No public video at this link')
    assert friendly_error('[x] 1: Connection reset. Please retry later') == 'Connection reset'



def test_parse_vtt_merges_rolling_captions():
    vtt = """WEBVTT

00:00:00.000 --> 00:00:02.500
<c>Hello</c> everyone

00:00:02.500 --> 00:00:04.000
Hello everyone

1
00:01:04.250 --> 00:01:06.000
Second line
"""
    assert parse_vtt(vtt) == [
        {'start': 0.0, 'end': 4.0, 'text': 'Hello everyone'},
        {'start': 64.25, 'end': 66.0, 'text': 'Second line'},
    ]


def test_pick_caption_language():
    assert pick_caption_language(['en', 'es'], None) == 'en'
    assert pick_caption_language(['en-US', 'es'], 'en') == 'en-US'
    assert pick_caption_language(['es'], 'en') is None
    assert pick_caption_language([], None) is None


def test_pricing_minutes():
    assert started_minutes(None) == 1
    assert started_minutes(59) == 1
    assert started_minutes(61) == 2
    assert extra_minutes(180) == 0
    assert extra_minutes(181) == 1
    assert extra_minutes(600) == 7
    assert high_accuracy_minutes(90, 'high', 'speech-recognition') == 2
    assert high_accuracy_minutes(90, 'high', 'captions') == 0
    assert high_accuracy_minutes(90, 'standard', 'speech-recognition') == 0
