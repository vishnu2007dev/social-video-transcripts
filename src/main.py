import asyncio
import shutil
import tempfile
from datetime import datetime, timezone

from apify import Actor

from .captions import parse_vtt
from .media import MediaError, caption_languages, download_audio, download_captions, fetch_info, pick_caption_language
from .platforms import clean_title, detect_platform, friendly_error, normalize_url
from .pricing import extra_minutes, high_accuracy_minutes
from .transcribe import Transcriber


def _urls(raw) -> tuple[list[str], list[str]]:
    seen, out, bad = set(), [], []
    for item in raw or []:
        text = item.get('url') if isinstance(item, dict) else str(item)
        url = normalize_url(text)
        if not url:
            bad.append(str(text))
        elif url not in seen:
            seen.add(url)
            out.append(url)
    return out, bad


def _date(s: str | None) -> str | None:
    return f'{s[:4]}-{s[4:6]}-{s[6:8]}' if s and len(s) == 8 and s.isdigit() else None


def _metadata(url: str, platform: str, info: dict) -> dict:
    author = info.get('uploader') or info.get('channel') or None
    tidy = clean_title(info.get('title'), platform, author)
    return {
        'url': url,
        'platform': platform,
        'videoId': info.get('id'),
        'title': tidy['title'],
        'description': info.get('description') or None,
        'author': author or tidy['author'],
        'authorUrl': info.get('uploader_url') or info.get('channel_url') or None,
        'uploadDate': _date(info.get('upload_date')),
        'durationSeconds': round(info['duration'], 1) if info.get('duration') else None,
        'viewCount': info.get('view_count'),
        'likeCount': info.get('like_count'),
        'commentCount': info.get('comment_count') or tidy['commentCount'],
        'repostCount': info.get('repost_count'),
        'thumbnail': info.get('thumbnail'),
    }


async def main() -> None:
    async with Actor:
        inp = await Actor.get_input() or {}
        urls, bad = _urls(inp.get('videoUrls'))
        for text in bad:
            Actor.log.warning(f'Skipped, not a link: {text!r}')
        quality = 'high' if inp.get('quality') == 'high' else 'standard'
        language = (inp.get('language') or '').strip().lower() or None
        translate = bool(inp.get('translateToEnglish'))
        use_captions = inp.get('useCaptions', True)
        include_segments = inp.get('includeSegments', True)
        max_minutes = int(inp.get('maxDurationMinutes') or 30)
        fail_on_error = bool(inp.get('failOnError'))

        if not urls:
            await Actor.fail(status_message='Add at least one video link in "Video links".')
            return

        Actor.log.info(f'{len(urls)} videos, quality={quality}, language={language or "auto"}, translate={translate}')
        transcriber = Transcriber()
        charging = Actor.get_charging_manager()
        done = failed = silent = 0

        for url in urls:
            # Do not start work that the user's spending limit cannot pay for.
            if charging.compute_chargeable().get('transcript') == 0:
                Actor.log.warning('Reached the maximum cost you set for this run. Stopping.')
                break

            platform = detect_platform(url)
            workdir = tempfile.mkdtemp()
            record: dict = {'url': url, 'platform': platform}
            try:
                info = await asyncio.to_thread(fetch_info, url)
                record = _metadata(url, platform, info)
                duration = record['durationSeconds']
                if info.get('is_live') or info.get('live_status') in ('is_live', 'is_upcoming'):
                    raise MediaError('Live streams are not supported. Try again once the broadcast has ended.')
                if duration and duration > max_minutes * 60:
                    raise MediaError(f'video is {duration / 60:.0f} minutes, longer than maxDurationMinutes ({max_minutes})')

                segments, detected, source = None, None, 'speech-recognition'
                # Platform captions are free and instant; use them when they match what was asked for.
                cap_lang = pick_caption_language(caption_languages(info), language) if use_captions and not translate else None
                if cap_lang:
                    vtt = await asyncio.to_thread(download_captions, url, cap_lang, workdir)
                    if vtt and (segments := parse_vtt(vtt)):
                        detected, source = cap_lang.split('-')[0], 'captions'
                if not segments:
                    audio = await asyncio.to_thread(download_audio, url, workdir, max_minutes * 60)
                    segments, detected = await asyncio.to_thread(transcriber.transcribe, audio, quality, language, translate)
                if not duration and segments:
                    duration = record['durationSeconds'] = segments[-1]['end']

                text = ' '.join(s['text'] for s in segments).strip()
                record.update({
                    'status': 'ok',
                    'error': None,
                    'language': 'en' if translate else detected,
                    'translatedToEnglish': translate,
                    'transcriptSource': source,
                    'transcript': text,
                    'wordCount': len(text.split()),
                    'segments': segments if include_segments else None,
                    'scrapedAt': datetime.now(timezone.utc).isoformat(),
                })
                if not text:
                    # Music or silence only: report it, but never charge for an empty transcript.
                    record.update({'status': 'no-speech', 'error': 'No speech detected in this video.', 'segments': [] if include_segments else None})
                    await Actor.push_data(record)
                    Actor.log.info(f'NO SPEECH {platform} {url} (not charged)')
                    silent += 1
                    continue
                result = await Actor.push_data(record, charged_event_name='transcript')
                if n := extra_minutes(duration):
                    await Actor.charge('extra-minute', count=n)
                if n := high_accuracy_minutes(duration, quality, source):
                    await Actor.charge('high-accuracy-minute', count=n)
                done += 1
                Actor.log.info(f'OK {platform} {url} ({source}, {len(text.split())} words)')
                if result.event_charge_limit_reached:
                    Actor.log.warning('Reached the maximum cost you set for this run. Stopping.')
                    break
            except Exception as err:
                # Failed videos are reported but never charged.
                failed += 1
                message = friendly_error(str(err) or err.__class__.__name__)
                Actor.log.warning(f'FAILED {url}: {message}')
                record.update({'status': 'failed', 'error': message, 'transcript': None,
                               'scrapedAt': datetime.now(timezone.utc).isoformat()})
                await Actor.push_data(record)
            finally:
                shutil.rmtree(workdir, ignore_errors=True)

        await Actor.set_value('OUTPUT', {'transcribed': done, 'failed': failed, 'noSpeech': silent, 'requested': len(urls)})
        summary = f'Done: {done} transcribed, {silent} without speech, {failed} failed.'
        if fail_on_error and failed:
            # For scheduled health checks: surface a broken platform as a failed run.
            await Actor.fail(status_message=summary)
            return
        await Actor.set_status_message(summary)
