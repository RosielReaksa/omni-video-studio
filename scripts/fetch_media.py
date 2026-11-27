#!/usr/bin/env python3
"""Fetch reusable stock or user-authorized web media and normalize it for Remotion."""

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from analyze_audio import write_json

HEADERS = {"User-Agent": "OmniVideoStudio/1.0 (https://github.com/omni-video-studio; dev@omnivideo.org)"}
MAX_BYTES = 256 * 1024 * 1024
TIME = re.compile(r"(?:[0-9]+:[0-5][0-9]:[0-5][0-9]|[0-9]+)(?:\.[0-9]+)?")
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov", ".m4v", ".mkv"}


def web_url(url):
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username is not None:
        raise ValueError("A media URL must be an HTTP(S) URL without embedded credentials.")
    return url


def timestamp(value):
    if not TIME.fullmatch(value):
        raise ValueError("Clip times must be seconds or HH:MM:SS, optionally with decimals.")
    total = 0.0
    for part in value.split(":"):
        total = total * 60 + float(part)
    return total


def response_json(requests, url, params, headers=HEADERS):
    with requests.get(url, params=params, headers=headers, timeout=(10, 30)) as response:
        response.raise_for_status()
        return response.json()


def pexels(requests, query, media_type, key):
    endpoint = "videos/search" if media_type == "video" else "v1/search"
    data = response_json(
        requests, f"https://api.pexels.com/{endpoint}", {"query": query, "per_page": 8},
        {**HEADERS, "Authorization": key},
    )
    if media_type == "video":
        for video in data.get("videos", []):
            files = [
                file for file in video.get("video_files", [])
                if file.get("file_type") == "video/mp4" and file.get("link")
                and 0 < max(file.get("width") or 0, file.get("height") or 0) <= 1920
            ]
            if files:
                best = max(files, key=lambda f: (f.get("height") or 0) * (f.get("width") or 0))
                return best["link"], {
                    "provider": "Pexels", "source": video["url"],
                    "creator": video.get("user", {}).get("name"),
                    "licenseUrl": "https://www.pexels.com/license/",
                }
    else:
        for photo in data.get("photos", []):
            url = photo.get("src", {}).get("large2x")
            if url:
                return url, {
                    "provider": "Pexels", "source": photo["url"], "creator": photo.get("photographer"),
                    "licenseUrl": "https://www.pexels.com/license/",
                }
    return None


def commons(requests, query):
    data = response_json(requests, "https://commons.wikimedia.org/w/api.php", {
        "action": "query", "generator": "search", "gsrsearch": f"filetype:bitmap {query}",
        "gsrnamespace": 6, "gsrlimit": 8, "prop": "imageinfo", "iiprop": "url|mime|extmetadata",
        "iiurlwidth": 1920, "format": "json",
    })
    pages = data.get("query", {}).get("pages", {})
    for page in sorted(pages.values(), key=lambda p: p.get("index", 0)):
        for info in page.get("imageinfo", []):
            if info.get("mime") not in {"image/jpeg", "image/png", "image/webp"}:
                continue
            metadata = info.get("extmetadata", {})
            license_name = metadata.get("LicenseShortName", {}).get("value")
            if not license_name or not license_name.lower().startswith(
                ("cc by", "cc0", "public domain")
            ):
                continue
            return info.get("thumburl") or info["url"], {
                "provider": "Wikimedia Commons", "source": info["descriptionurl"],
                "creatorHtml": metadata.get("Artist", {}).get("value"),
                "creditHtml": metadata.get("Credit", {}).get("value"),
                "license": license_name, "licenseUrl": metadata.get("LicenseUrl", {}).get("value"),
            }
    return None


def download(requests, url, dest):
    with requests.get(web_url(url), headers=HEADERS, stream=True, timeout=(10, 30)) as response:
        response.raise_for_status()
        if int(response.headers.get("Content-Length") or 0) > MAX_BYTES:
            raise ValueError("Media exceeds 256 MiB. Choose a smaller source or clip.")
        size = 0
        with dest.open("wb") as file:
            for chunk in response.iter_content(chunk_size=65_536):
                size += len(chunk)
                if size > MAX_BYTES:
                    raise ValueError("Media exceeds 256 MiB. Choose a smaller source or clip.")
                file.write(chunk)


def web_video(url, stage, start, end):
    command = [
        sys.executable, "-m", "yt_dlp", "--ignore-config", "--no-playlist", "--no-progress",
        "--max-filesize", "256M", "-f", "bv*[height<=?1080]+ba/b[height<=?1080]/bv[height<=?1080]",
        "--merge-output-format", "mp4", "-o", str(stage / "download.%(ext)s"),
    ]
    if start is not None:
        command += ["--download-sections", f"*{start}-{end}", "--force-keyframes-at-cuts"]
    subprocess.run([*command, "--", web_url(url)], check=True)
    files = [path for path in stage.glob("download.*") if path.is_file()]
    if len(files) != 1 or files[0].stat().st_size > MAX_BYTES:
        raise ValueError("No single clip under 256 MiB was downloaded.")
    return files[0]


def import_requests():
    try:
        import requests
    except ImportError as exc:
        raise ValueError("Install requests with python -m pip install requests.") from exc
    return requests


def convert(source, dest, media_type, duration=None, seek=None):
    command = ["ffmpeg", "-nostdin", "-v", "error", "-y", "-abort_on", "empty_output_stream"]
    if seek is not None:
        command += ["-ss", str(seek)]
    command += ["-i", str(source), "-map", "0:v:0"]
    if media_type == "image":
        command += ["-frames:v", "1", "-q:v", "2"]
    else:
        command += [
            "-map", "0:a:0?", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
            "-c:v", "libx264", "-crf", "22", "-preset", "fast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-movflags", "+faststart",
        ]
        if duration is not None:
            command += ["-t", str(duration)]
    subprocess.run([*command, str(dest)], check=True)
    if not dest.is_file() or not dest.stat().st_size:
        raise ValueError("The downloaded media could not be decoded.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--query", help="Search for stock media")
    source.add_argument("--url", help="User-authorized image or video URL")
    parser.add_argument("--type", choices=("image", "video"),
                        help="Defaults to image, or video for a URL with an .mp4 destination")
    parser.add_argument("--start", help="Start time for a direct video clip")
    parser.add_argument("--end", help="End time for a direct video clip")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    media_type = args.type or ("video" if args.url and args.out.suffix.lower() == ".mp4" else "image")
    if args.out.suffix.lower() not in ((".jpg", ".jpeg") if media_type == "image" else (".mp4",)):
        parser.error("Use a .jpg/.jpeg destination for images or .mp4 for video.")
    if args.start is not None or args.end is not None:
        if not (args.url and media_type == "video" and args.start and args.end):
            parser.error("--start and --end must be supplied together for a video URL.")
    try:
        duration = timestamp(args.end) - timestamp(args.start) if args.start else None
        if duration is not None and duration <= 0:
            raise ValueError("Clip end must follow clip start.")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=args.out.parent.resolve()) as directory:
            stage = Path(directory)
            seek = None
            if args.url and media_type == "video":
                extension = Path(urlsplit(args.url).path).suffix.lower()
                if extension in VIDEO_EXTENSIONS:
                    raw = stage / f"source{extension}"
                    download(import_requests(), args.url, raw)
                    seek = timestamp(args.start) if args.start else None
                else:
                    raw = web_video(args.url, stage, args.start, args.end)
                provenance = {"provider": "User-supplied URL", "source": args.url}
            else:
                requests = import_requests()
                key = os.environ.get("PEXELS_API_KEY", "").strip()
                hit = None
                if args.url:
                    hit = args.url, {"provider": "User-supplied URL", "source": args.url}
                elif key:
                    try:
                        hit = pexels(requests, args.query, media_type, key)
                    except requests.RequestException:
                        if media_type == "video":
                            raise
                if not hit and media_type == "image":
                    hit = commons(requests, args.query)
                if not hit:
                    raise ValueError("No suitable media found. Try a different query, Pexels API key, or authorized URL.")
                url, provenance = hit
                raw = stage / "source"
                download(requests, url, raw)
            output = stage / ("normalized" + args.out.suffix.lower())
            convert(raw, output, media_type, duration, seek)
            if args.start:
                provenance.update({"start": args.start, "end": args.end})
            provenance["asset"] = args.out.name
            sidecar = stage / "source.json"
            write_json(sidecar, provenance)
            output.replace(args.out)
            sidecar.replace(args.out.with_suffix(args.out.suffix + ".source.json"))
        print(args.out)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Media fetch failed: {exc}\n")
    except Exception as exc:
        parser.exit(1, f"Media fetch failed ({type(exc).__name__}). Check network access or choose another source.\n")


if __name__ == "__main__":
    main()
