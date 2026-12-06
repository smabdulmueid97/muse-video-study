#!/usr/bin/env python3
"""Download a video from any supported site and prepare it for study by Muse.

Works with YouTube, Facebook, Instagram, TikTok, Bilibili, and the 1,700+
other sites yt-dlp supports. Search words search YouTube; every other site
takes a direct video URL.

For each video this creates a study folder containing:
  video.mp4       the downloaded video
  audio.mp3       extracted audio (or audio.wav)
  frames/         still frames extracted at a fixed interval
  transcript.txt  plain-text transcript built from subtitles, when available
  metadata.json   video metadata from yt-dlp
  download.log    yt-dlp's full output, kept so failures can be diagnosed
  STUDY.md        a short summary of what was downloaded

Usage:
  python3 study.py "https://www.youtube.com/watch?v=VIDEO_ID"
  python3 study.py "https://www.tiktok.com/@user/video/VIDEO_ID"
  python3 study.py "https://www.bilibili.com/video/VIDEO_ID"
  python3 study.py "search words" --max-height 720 --frames-every 5
  python3 study.py URL --section "*00:00-00:30"   # only study a section
  python3 study.py URL --cookies-from-browser chrome   # login-walled sites
  python3 study.py --check
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


def log(msg):
    print(f"[study] {msg}", flush=True)


def find_ytdlp():
    """Return the yt-dlp command as a list, or None."""
    env = os.environ.get("YTDLP_BIN")
    if env and Path(env).exists():
        return [env]
    candidates = [
        Path("/opt/muse-youtube-study/bin/yt-dlp"),
        Path.home() / ".cache/muse-youtube-study/bin/yt-dlp",
        Path(__file__).resolve().parent / ".bin/yt-dlp",
    ]
    for c in candidates:
        if c.exists():
            return [str(c)]
    found = shutil.which("yt-dlp")
    if found:
        return [found]
    return None


def net_args():
    """Extra yt-dlp network arguments for this environment."""
    args = []
    proxy = (os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
             or os.environ.get("all_proxy") or os.environ.get("ALL_PROXY"))
    if proxy:
        args += ["--proxy", proxy]
    if shutil.which("node"):
        args += ["--js-runtimes", "node"]
    return args


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


# Give slow or flaky connections longer before a read counts as dead.
# yt-dlp's own retry defaults (10 HTTP/fragment retries, 3 extractor
# retries) already apply on top of this.
NET_OPTS = ["--socket-timeout", "30"]


def run_logged(cmd, log_path):
    """Run cmd, streaming its output to the console and to log_path."""
    with open(log_path, "w", encoding="utf-8") as log_file:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True)
        for line in proc.stdout:
            print(line, end="", flush=True)
            log_file.write(line)
        return proc.wait()


def check():
    ok = True

    def report(name, passed, detail=""):
        nonlocal ok
        print(f"{'PASS' if passed else 'FAIL'}  {name}  {detail}")
        ok = ok and passed

    ytdlp = find_ytdlp()
    report("yt-dlp", bool(ytdlp), " ".join(ytdlp) if ytdlp else "missing - run ./setup.sh")
    if ytdlp:
        v = run(ytdlp + ["--version"])
        report("yt-dlp runs", v.returncode == 0, v.stdout.strip())
    report("ffmpeg", bool(shutil.which("ffmpeg")))
    report("ffprobe", bool(shutil.which("ffprobe")))
    print("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED - run ./setup.sh")
    return 0 if ok else 1


def sanitise(text, limit=60):
    text = re.sub(r"[^\w\- ]+", "", text).strip()
    text = re.sub(r"\s+", "-", text)
    return (text[:limit].strip("-") or "video")


def srt_to_text(srt_path):
    lines = []
    for raw in Path(srt_path).read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.isdigit() or "-->" in line:
            continue
        line = re.sub(r"<[^>]+>", "", line).strip()
        if line and (not lines or lines[-1] != line):
            lines.append(line)
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(
        description="Download a video from any supported site for study.")
    ap.add_argument("url", nargs="?",
                    help="video URL from any supported site, or YouTube search words")
    ap.add_argument("--out", default="studies", help="output directory")
    ap.add_argument("--name", default=None, help="study folder name")
    ap.add_argument("--max-height", type=int, default=1080)
    ap.add_argument("--frames-every", type=float, default=10,
                    help="extract one frame every N seconds; 0 = no frames")
    ap.add_argument("--audio", default="mp3", choices=["mp3", "wav", "none"])
    ap.add_argument("--subs", default="en.*", help="subtitle language pattern")
    ap.add_argument("--section", default=None,
                    help='download only a section, e.g. "*00:00-00:30"')
    ap.add_argument("--cookies", default=None,
                    help="cookies file for sites that need a signed-in session")
    ap.add_argument("--cookies-from-browser", default=None,
                    help="read cookies from a browser, e.g. chrome or firefox")
    ap.add_argument("--check", action="store_true", help="verify setup and exit")
    args = ap.parse_args()

    if args.check:
        return check()
    if not args.url:
        ap.error("a video URL or search words are required")

    ytdlp = find_ytdlp()
    if not ytdlp:
        print("yt-dlp not found. Run ./setup.sh first.", file=sys.stderr)
        return 1
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            print(f"{tool} not found. Run ./setup.sh first.", file=sys.stderr)
            return 1

    target = args.url
    if not target.startswith(("http://", "https://", "ytsearch")):
        target = f"ytsearch1:{target}"

    cookie_args = []
    if args.cookies:
        cookie_args += ["--cookies", args.cookies]
    if args.cookies_from_browser:
        cookie_args += ["--cookies-from-browser", args.cookies_from_browser]

    log("fetching video metadata")
    meta_run = run(ytdlp + net_args() + cookie_args +
                   ["--dump-single-json", "--no-playlist"] + NET_OPTS + [target])
    if meta_run.returncode != 0:
        print("yt-dlp could not read this video:", file=sys.stderr)
        # Keep the tail of yt-dlp's own message: the useful detail (which
        # host failed, certificate or timeout) is rarely on the last line.
        err_lines = meta_run.stderr.strip().splitlines()
        print("\n".join(err_lines[-15:]) if err_lines else "unknown error",
              file=sys.stderr)
        return 1
    meta = json.loads(meta_run.stdout)
    if meta.get("entries"):
        meta = meta["entries"][0]
    title = meta.get("title", "video")
    video_id = meta.get("id", "unknown")
    folder = Path(args.out) / (args.name or f"{sanitise(title)}-{video_id}")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "metadata.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"study folder: {folder}")

    log("downloading video and subtitles")
    cmd = ytdlp + net_args() + cookie_args + [
        "--no-playlist",
        "-f", f"bv*[height<={args.max_height}]+ba/b[height<={args.max_height}]/b",
        "--merge-output-format", "mp4",
        "--write-subs", "--write-auto-subs",
        "--sub-langs", args.subs, "--convert-subs", "srt",
        "-o", str(folder / "video.%(ext)s"),
    ] + NET_OPTS
    if args.section:
        cmd += ["--download-sections", args.section, "--force-keyframes-at-cuts"]
    cmd.append(target)
    # Keep yt-dlp's full output in the study folder so a failed download
    # can be diagnosed afterwards instead of leaving only a summary.
    download_log = folder / "download.log"
    dl_code = run_logged(cmd, download_log)
    if dl_code != 0:
        print("Download failed. The site may be blocking this network or the "
              "video may need sign-in (try --cookies-from-browser); "
              "yt-dlp's message above says which. "
              f"Full output saved to {download_log}.",
              file=sys.stderr)
        return 1

    videos = [p for p in folder.glob("video.*")
              if p.suffix not in (".srt", ".json", ".part")]
    if not videos:
        print("Download finished but no video file was found.", file=sys.stderr)
        return 1
    video = videos[0]
    log(f"video saved: {video}")

    audio_path = None
    if args.audio != "none":
        audio_path = folder / f"audio.{args.audio}"
        codec = ["-c:a", "libmp3lame", "-b:a", "192k"] if args.audio == "mp3" \
            else ["-c:a", "pcm_s16le"]
        r = run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                 "-i", str(video), "-vn"] + codec + [str(audio_path)])
        if r.returncode == 0:
            log(f"audio saved: {audio_path}")
        else:
            audio_path = None
            log("audio extraction failed; continuing without it")

    frame_count = 0
    if args.frames_every > 0:
        frames_dir = folder / "frames"
        frames_dir.mkdir(exist_ok=True)
        r = run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                 "-i", str(video), "-vf", f"fps=1/{args.frames_every}",
                 str(frames_dir / "frame-%04d.jpg")])
        if r.returncode == 0:
            frame_count = len(list(frames_dir.glob("frame-*.jpg")))
            log(f"frames saved: {frame_count}")

    transcript_path = None
    srts = sorted(folder.glob("video.*.srt"))
    if srts:
        text = srt_to_text(srts[0])
        if text:
            transcript_path = folder / "transcript.txt"
            transcript_path.write_text(text + "\n", encoding="utf-8")
            log(f"transcript saved: {transcript_path}")

    duration = meta.get("duration")
    uploader = (meta.get("uploader") or meta.get("channel")
                or meta.get("creator") or "unknown")
    source = meta.get("webpage_url") or meta.get("original_url") or target
    summary = [
        f"# {title}",
        "",
        f"- Site: {meta.get('extractor_key') or meta.get('extractor') or 'unknown'}",
        f"- Uploader: {uploader}",
        f"- Source: {source}",
        f"- Duration: {duration} seconds" if duration else "- Duration: unknown",
        f"- Video: {video.name}",
        f"- Audio: {audio_path.name if audio_path else 'none'}",
        f"- Frames: {frame_count}",
        f"- Transcript: {'transcript.txt' if transcript_path else 'no subtitles available'}",
        "- Download log: download.log",
        "",
    ]
    (folder / "STUDY.md").write_text("\n".join(summary), encoding="utf-8")
    log(f"study ready: {folder}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
