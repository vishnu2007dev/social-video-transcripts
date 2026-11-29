# Social Video Transcripts: Facebook, X & LinkedIn to Text

Turn **Facebook reels and videos**, **X (Twitter) videos** and **LinkedIn videos** into clean text. Paste the links, get the full transcript, timestamped segments, the spoken language and the video's stats, ready for ChatGPT, Claude, spreadsheets or your own app.

- **No login, no cookies, no API keys.** Works with public videos.
- **Pay only for transcripts that succeed.** Failed links and videos with no speech are free.
- **Timestamps included**, so you can quote, cut clips or build subtitles.
- **Translate to English** in the same run, from around 100 spoken languages.
- **Uses platform captions when they exist** (common on LinkedIn): exact and instant.

## What people use it for

- **Content repurposing**: turn a viral reel or a founder's LinkedIn video into a blog post, thread or newsletter with AI.
- **Social listening and research**: read what is said in videos about your brand, product or market, not just the captions.
- **Competitor and creator analysis**: collect the scripts of top performing videos and find the hooks that work.
- **AI pipelines and RAG**: feed spoken content from social platforms into your knowledge base or agent.
- **Accessibility and subtitles**: get timed text for videos that have none.

## How to use it

1. Paste one or more video links into **Video links**.
2. Optionally set the spoken language, switch on **Translate to English**, or pick **High** accuracy for noisy audio.
3. Click **Start**. Each video takes a few seconds to a minute.
4. Download the results as JSON, CSV or Excel, or connect them to Google Sheets, Make, Zapier or the Apify API.

### Supported links

| Platform | Examples |
|---|---|
| Facebook | `facebook.com/reel/...`, `facebook.com/<page>/videos/...`, `facebook.com/watch?v=...`, `fb.watch/...` |
| X (Twitter) | `x.com/<user>/status/...`, `twitter.com/<user>/status/...` |
| LinkedIn | `linkedin.com/posts/...` video posts |
| TikTok | `tiktok.com/@<user>/video/...` |

The video has to be public: if you can watch it in a private browser window without logging in, it works.

## Input example

```json
{
    "videoUrls": [
        "https://x.com/SpaceX/status/2121715216597827756",
        "https://www.facebook.com/reel/1507722747521363/"
    ],
    "translateToEnglish": false,
    "quality": "standard"
}
```

## Output example

One item per link:

```json
{
    "url": "https://x.com/SpaceX/status/2121715216597827756",
    "platform": "x",
    "status": "ok",
    "videoId": "2121715092903596032",
    "title": "SpaceX - Mechazilla catches Starship! Congratulations to the entire SpaceX team",
    "author": "SpaceX",
    "authorUrl": "https://twitter.com/SpaceX",
    "uploadDate": "2026-11-14",
    "durationSeconds": 92.7,
    "viewCount": 18069192,
    "likeCount": 141350,
    "commentCount": 6800,
    "repostCount": 27372,
    "language": "en",
    "translatedToEnglish": false,
    "transcriptSource": "speech-recognition",
    "transcript": "All right everybody lock in, 45 seconds to landing burn, we're gonna look for three raptor engines...",
    "wordCount": 24,
    "segments": [
        { "start": 0.0, "end": 4.2, "text": "All right everybody lock in, 45 seconds to landing burn" }
    ],
    "error": null
}
```

`status` is `ok`, `no-speech` (music or silence only, not charged) or `failed` (with a readable `error`, not charged). `transcriptSource` says whether the text came from the platform's own captions or from speech recognition.

## Pricing

Pay per result, no subscription:

| Event | Price |
|---|---|
| Transcript (per video, first 3 minutes included) | $0.01 |
| Each extra minute after the first 3 | $0.004 |
| High accuracy, per minute (only when you choose it) | $0.01 |

A typical reel or short clip costs **one cent**. Failed links and videos without speech cost nothing. Set a maximum cost per run in the run options and the Actor stops before going over it. **Skip videos longer than** protects you from accidentally transcribing a two hour livestream.

## Tips

- **Standard** accuracy is right for most videos. Use **High** for strong accents, background music or several speakers.
- Leave **Spoken language** empty; it is detected automatically. Set it only if detection guesses wrong on very short clips.
- Live broadcasts cannot be transcribed while they are live. Run it again after the broadcast ends.

## FAQ

**Is it legal?** It reads only public videos that anyone can watch without an account, and returns their spoken words. You are responsible for how you use the transcripts, including respecting copyright and the platforms' terms.

**Why did a link fail?** Usually because the video is private, deleted, or only visible to logged in users. The `error` field says which. Failed links are not charged.

**Can you add another platform?** Open an issue on the Actor page and say which one.

## For developers

Python 3.12 on the Apify SDK. Videos are read with [yt-dlp](https://github.com/yt-dlp/yt-dlp) and transcribed on the Actor's own CPU with [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (Whisper `base` for standard, `small` for high accuracy), so there is no third party API.

| Path | What it does |
|---|---|
| `src/main.py` | Reads input, processes each link, charges per successful transcript |
| `src/media.py` | yt-dlp: metadata, captions and audio. Installs the newest yt-dlp and retries once if a platform change breaks the bundled one |
| `src/transcribe.py` | Whisper speech recognition |
| `src/captions.py` | WebVTT caption parsing |
| `src/platforms.py` | Link detection, title cleanup, readable error messages |
| `src/pricing.py` | Pay per event minute rules |
| `.actor/` | Apify configuration: input form, output table, output schema |

Run the tests with `pip install pytest numpy && pytest`. Deploy by linking this repository as the Actor's Git source in Apify Console, or with `apify push`.

## License

MIT, see [LICENSE](LICENSE).
