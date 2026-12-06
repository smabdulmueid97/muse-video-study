# Muse Video Study

Downloads a video from any supported site and prepares it for Muse to
study: the video itself, extracted audio, still frames at a fixed interval,
a plain-text transcript from subtitles when available, and the video
metadata.

Supported sites include YouTube, Facebook, Instagram, TikTok, Bilibili,
X/Twitter, Reddit, and Vimeo — 1,700+ sites in total through yt-dlp.
Search words search YouTube; every other site takes a direct video URL.

## Setup (for Muse)

```bash
git clone <this-repo-url>
cd muse-youtube-study
./setup.sh
```

`setup.sh` installs yt-dlp (and ffmpeg if missing), then runs
`study.py --check`. A healthy setup ends with `ALL CHECKS PASSED`.

## Study a video

```bash
# YouTube, TikTok, Bilibili, Facebook, Instagram — any supported site
./study.sh "https://www.youtube.com/watch?v=VIDEO_ID"
./study.sh "https://www.tiktok.com/@user/video/VIDEO_ID"
./study.sh "https://www.bilibili.com/video/VIDEO_ID"
./study.sh "https://www.facebook.com/watch/?v=VIDEO_ID"
./study.sh "https://www.instagram.com/reel/VIDEO_ID/"

# Search words search YouTube; smaller download, frame every 5 seconds
./study.sh "big buck bunny" --max-height 720 --frames-every 5

# Study only the first 30 seconds
./study.sh "https://www.youtube.com/watch?v=VIDEO_ID" --section "*00:00-00:30"

# Sites that need a signed-in session (often Facebook/Instagram)
./study.sh "https://www.instagram.com/reel/VIDEO_ID/" --cookies-from-browser chrome
```

Each run creates a folder under `studies/`:

| File | What it is |
|---|---|
| `video.mp4` | The downloaded video |
| `audio.mp3` | Extracted audio (`--audio wav` or `--audio none` to change) |
| `frames/` | Still frames, one every `--frames-every` seconds |
| `transcript.txt` | Plain-text transcript from subtitles, when available |
| `metadata.json` | Title, channel, duration, description, and more |
| `download.log` | yt-dlp's full output, kept so failures can be diagnosed |
| `STUDY.md` | Short summary of the study folder |

## Options

| Option | Default | Meaning |
|---|---|---|
| `--out` | `studies` | Output directory |
| `--name` | from title | Study folder name |
| `--max-height` | `1080` | Highest video height to download |
| `--frames-every` | `10` | Seconds between frames; `0` disables frames |
| `--audio` | `mp3` | Extracted audio format: `mp3`, `wav`, or `none` |
| `--subs` | `en.*` | Subtitle language pattern for the transcript |
| `--section` | — | Download only a section, e.g. `"*00:00-00:30"` |
| `--cookies` | — | Cookies file for sites that need a signed-in session |
| `--cookies-from-browser` | — | Read cookies from a browser, e.g. `chrome` |
| `--check` | — | Verify the setup and exit |

## Notes

- Use this for videos you have the right to study. The tool does not bypass
  DRM, paywalls, or sign-in restrictions.
- Some sites block downloads from datacentre networks or ask for sign-in
  (Facebook and Instagram often do). Use `--cookies-from-browser` with your
  own signed-in browser session for those. When a download fails, yt-dlp's
  own message says why, and the tool reports the failure instead of
  producing a partial study folder. The
  full yt-dlp output is kept in `download.log` in the study folder, and
  metadata failures print the tail of yt-dlp's error (which host failed,
  certificate or timeout) rather than only its last line.
- Transcripts come from the video's subtitles (including automatic captions).
  Videos without subtitles produce no `transcript.txt`.
