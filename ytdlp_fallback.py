"""
yt-dlp fallback for extracting transcripts from age-restricted YouTube videos.

When youtube-transcript-api fails due to age restrictions, this module uses
yt-dlp with browser cookie authentication to extract subtitles, then parses
the resulting VTT file. Uses yt-dlp's Python API with ignore_no_formats_error
to ensure subtitles are downloaded even when video formats can't be resolved.
"""

import html
import os
import re
import tempfile
from typing import Optional


def parse_vtt(vtt_content: str) -> list[dict]:
    """Parse WebVTT subtitle content into a list of transcript segments.

    Args:
        vtt_content: Raw WebVTT file content.

    Returns:
        List of dicts with keys: start (float), duration (float), text (str).
    """
    segments = []
    # Match VTT cue blocks: timestamp line followed by text lines
    # Format: 00:00:01.234 --> 00:00:04.567
    cue_pattern = re.compile(
        r"(\d{2}:\d{2}:\d{2}\.\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}\.\d{3})"
    )

    lines = vtt_content.split("\n")
    i = 0
    while i < len(lines):
        match = cue_pattern.match(lines[i].strip())
        if match:
            start_ts = match.group(1)
            end_ts = match.group(2)
            start_secs = _timestamp_to_seconds(start_ts)
            end_secs = _timestamp_to_seconds(end_ts)
            duration = round(end_secs - start_secs, 3)

            # Skip freeze-frame cues (near-zero duration, just hold previous text)
            if duration < 0.02:
                i += 1
                while i < len(lines) and lines[i].strip() and not cue_pattern.match(lines[i].strip()):
                    i += 1
                continue

            # Collect text lines until blank line or next cue.
            # YouTube auto-subs sometimes have a blank spacer line immediately
            # after the timestamp before the actual text — skip that one.
            i += 1
            # Skip a single blank spacer line right after the timestamp
            if i < len(lines) and not lines[i].strip():
                i += 1
            text_parts = []
            while i < len(lines) and lines[i].strip() and not cue_pattern.match(lines[i].strip()):
                # Strip VTT tags (<c>, timing tags, positioning)
                clean = re.sub(r"<[^>]+>", "", lines[i].strip())
                # Decode HTML entities (&gt;&gt; -> >>)
                clean = html.unescape(clean)
                if clean:
                    text_parts.append(clean)
                i += 1

            # For YouTube auto-subs with 2-line cues, line 1 is repeated
            # previous text and line 2 is the new text. Take only the last line.
            if len(text_parts) > 1:
                text = text_parts[-1]
            else:
                text = " ".join(text_parts)

            # Strip leading >> speaker indicators for cleaner output
            text = re.sub(r"^>>\s*", "", text).strip()

            if text:
                segments.append({
                    "start": round(start_secs, 2),
                    "duration": round(duration, 2),
                    "text": text,
                })
        else:
            i += 1

    # Deduplicate overlapping segments (VTT auto-subs often repeat lines)
    return _deduplicate_segments(segments)


def _deduplicate_segments(segments: list[dict]) -> list[dict]:
    """Remove duplicate/overlapping segments common in YouTube auto-generated VTT."""
    if not segments:
        return segments

    deduped = [segments[0]]
    for seg in segments[1:]:
        prev = deduped[-1]
        # Skip if same text as previous
        if seg["text"] == prev["text"]:
            continue
        # Skip if text is a substring of previous (progressive reveal)
        if seg["text"] in prev["text"]:
            continue
        # If previous text is a prefix of current, replace it (progressive reveal)
        if prev["text"] in seg["text"]:
            deduped[-1] = seg
            continue
        deduped.append(seg)

    return deduped


def _timestamp_to_seconds(ts: str) -> float:
    """Convert HH:MM:SS.mmm to seconds."""
    parts = ts.split(":")
    h = int(parts[0])
    m = int(parts[1])
    s = float(parts[2])
    return h * 3600 + m * 60 + s


def _format_timestamp(seconds: float) -> str:
    """Convert seconds to HH:MM:SS or MM:SS format."""
    total = int(seconds)
    h, remainder = divmod(total, 3600)
    m, s = divmod(remainder, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def fetch_transcript_ytdlp(
    video_id: str,
    language: str = "en",
    cookies_from_browser: Optional[str] = None,
) -> dict:
    """Fetch transcript using yt-dlp as a fallback for age-restricted videos.

    Uses yt-dlp's Python API with ignore_no_formats_error=True so that
    subtitles are still downloaded even when video format resolution fails
    (common with age-restricted videos and missing JS runtimes).

    Args:
        video_id: YouTube video ID.
        language: Language code for subtitles.
        cookies_from_browser: Browser name to pull cookies from (e.g., "chrome",
            "firefox", "safari"). If None, tries without auth first.

    Returns:
        Dict with transcript data matching fetch_transcript() format, or error.
    """
    try:
        import yt_dlp
    except ImportError:
        return {
            "success": False,
            "error": "yt-dlp is not installed. Install with: pip install yt-dlp",
        }

    with tempfile.TemporaryDirectory() as tmpdir:
        url = f"https://www.youtube.com/watch?v={video_id}"
        output_template = os.path.join(tmpdir, "%(id)s.%(ext)s")

        ydl_opts = {
            "skip_download": True,
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": [language],
            "subtitlesformat": "vtt",
            "outtmpl": output_template,
            "ignore_no_formats_error": True,
            "quiet": True,
            "no_warnings": True,
        }

        if cookies_from_browser:
            ydl_opts["cookiesfrombrowser"] = (cookies_from_browser,)

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
        except yt_dlp.utils.DownloadError as e:
            error_msg = str(e)
            if not cookies_from_browser and "Sign in" in error_msg:
                return {
                    "success": False,
                    "error": (
                        "Age-restricted video requires browser cookies. "
                        "Set cookies_from_browser to 'chrome', 'firefox', or 'safari'."
                    ),
                }
            return {
                "success": False,
                "error": f"yt-dlp failed: {error_msg[:500]}",
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"yt-dlp unexpected error: {str(e)[:500]}",
            }

        # Find the VTT file
        vtt_file = None
        for f in os.listdir(tmpdir):
            if f.endswith(".vtt"):
                vtt_file = os.path.join(tmpdir, f)
                break

        if not vtt_file:
            return {
                "success": False,
                "error": f"No subtitles found for language '{language}'. Try a different language.",
            }

        with open(vtt_file, "r", encoding="utf-8") as fh:
            vtt_content = fh.read()

        segments = parse_vtt(vtt_content)

        if not segments:
            return {
                "success": False,
                "error": "VTT file was empty or could not be parsed.",
            }

        formatted_segments = []
        full_text_parts = []
        for seg in segments:
            formatted_segments.append({
                "timestamp": _format_timestamp(seg["start"]),
                "start": seg["start"],
                "duration": seg["duration"],
                "text": seg["text"],
            })
            full_text_parts.append(seg["text"])

        return {
            "success": True,
            "video_id": video_id,
            "video_url": f"https://www.youtube.com/watch?v={video_id}",
            "language": language,
            "segment_count": len(formatted_segments),
            "segments": formatted_segments,
            "full_text": " ".join(full_text_parts),
            "source": "yt-dlp",
        }
