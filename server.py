#!/usr/bin/env python3
"""
YouTube Transcript MCP Server
Extracts transcripts from YouTube videos for use in Claude conversations.
"""

import re
import json
from typing import Optional
from mcp.server.fastmcp import FastMCP
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    AgeRestricted,
    TranscriptsDisabled,
    NoTranscriptFound,
    VideoUnavailable,
)
from ytdlp_fallback import fetch_transcript_ytdlp

# Default browser for cookie auth on age-restricted videos.
# Set to None to disable automatic fallback, or "chrome", "firefox", "safari".
COOKIES_FROM_BROWSER = "chrome"

mcp = FastMCP("youtube-transcript")


def extract_video_id(url_or_id: str) -> Optional[str]:
    """Extract YouTube video ID from various URL formats or a raw ID."""
    patterns = [
        r"(?:youtube\.com/watch\?v=)([a-zA-Z0-9_-]{11})",
        r"(?:youtu\.be/)([a-zA-Z0-9_-]{11})",
        r"(?:youtube\.com/embed/)([a-zA-Z0-9_-]{11})",
        r"(?:youtube\.com/shorts/)([a-zA-Z0-9_-]{11})",
        r"(?:youtube\.com/live/)([a-zA-Z0-9_-]{11})",
    ]
    for pattern in patterns:
        match = re.search(pattern, url_or_id)
        if match:
            return match.group(1)
    # Maybe it's already a raw video ID
    if re.match(r"^[a-zA-Z0-9_-]{11}$", url_or_id.strip()):
        return url_or_id.strip()
    return None


def format_timestamp(seconds: float) -> str:
    """Convert seconds to HH:MM:SS or MM:SS format."""
    total = int(seconds)
    h, remainder = divmod(total, 3600)
    m, s = divmod(remainder, 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def fetch_transcript(video_id: str, language: str = "en") -> dict:
    """Fetch transcript for a video. Returns dict with transcript data or error."""
    try:
        ytt_api = YouTubeTranscriptApi()
        transcript = ytt_api.fetch(video_id, languages=[language, "en"])

        segments = []
        full_text_parts = []

        for entry in transcript.snippets:
            segments.append(
                {
                    "timestamp": format_timestamp(entry.start),
                    "start": round(entry.start, 2),
                    "duration": round(entry.duration, 2),
                    "text": entry.text,
                }
            )
            full_text_parts.append(entry.text)

        full_text = " ".join(full_text_parts)

        return {
            "success": True,
            "video_id": video_id,
            "video_url": f"https://www.youtube.com/watch?v={video_id}",
            "language": language,
            "segment_count": len(segments),
            "segments": segments,
            "full_text": full_text,
        }

    except AgeRestricted:
        # Fall back to yt-dlp for age-restricted videos
        return fetch_transcript_ytdlp(
            video_id,
            language=language,
            cookies_from_browser=COOKIES_FROM_BROWSER,
        )
    except TranscriptsDisabled:
        return {"success": False, "error": "Transcripts are disabled for this video."}
    except NoTranscriptFound:
        return {
            "success": False,
            "error": f"No transcript found for language '{language}'. Try a different language code.",
        }
    except VideoUnavailable:
        return {"success": False, "error": "Video is unavailable or does not exist."}
    except Exception as e:
        return {"success": False, "error": f"Unexpected error: {str(e)}"}


@mcp.tool()
def get_transcript(
    url: str,
    language: str = "en",
    include_timestamps: bool = False,
) -> str:
    """
    Get the transcript of a YouTube video.

    Args:
        url: YouTube URL or video ID (supports youtube.com/watch, youtu.be, shorts, etc.)
        language: Language code for transcript (default: "en"). Examples: "es", "fr", "de", "ja"
        include_timestamps: If True, include timestamps with each segment. Default False for cleaner reading.

    Returns:
        The video transcript as text, optionally with timestamps.
    """
    video_id = extract_video_id(url)
    if not video_id:
        return f"Error: Could not extract a valid YouTube video ID from: {url}"

    result = fetch_transcript(video_id, language)

    if not result["success"]:
        return f"Error: {result['error']}"

    output_parts = [
        f"## YouTube Transcript",
        f"**Video:** {result['video_url']}",
        f"**Language:** {result['language']}",
        f"**Segments:** {result['segment_count']}",
        "",
        "---",
        "",
    ]

    if include_timestamps:
        for seg in result["segments"]:
            output_parts.append(f"[{seg['timestamp']}] {seg['text']}")
    else:
        output_parts.append(result["full_text"])

    return "\n".join(output_parts)


@mcp.tool()
def get_transcript_with_summary_prompt(
    url: str,
    language: str = "en",
    focus: str = "",
) -> str:
    """
    Get a YouTube video transcript packaged with a summary/analysis prompt.
    Great for quickly learning from a video -- returns the transcript plus
    instructions for Claude to summarize key points.

    Args:
        url: YouTube URL or video ID
        language: Language code for transcript (default: "en")
        focus: Optional focus area for the summary (e.g., "business strategy", "technical architecture", "key takeaways for sales teams")

    Returns:
        Transcript with an analysis prompt that Claude can act on.
    """
    video_id = extract_video_id(url)
    if not video_id:
        return f"Error: Could not extract a valid YouTube video ID from: {url}"

    result = fetch_transcript(video_id, language)

    if not result["success"]:
        return f"Error: {result['error']}"

    focus_instruction = ""
    if focus.strip():
        focus_instruction = f"\n- Pay special attention to content related to: **{focus.strip()}**"

    output = f"""## YouTube Video Transcript for Analysis

**Video:** {result['video_url']}
**Language:** {result['language']}
**Segments:** {result['segment_count']}

---

### Transcript

{result['full_text']}

---

### Analysis Instructions

Please analyze the transcript above and provide:

1. **Summary** -- What is this video about? Cover the main topic and thesis in 2-3 sentences.
2. **Key Points** -- The most important ideas, arguments, or insights presented.
3. **Notable Quotes or Claims** -- Any particularly strong or quotable statements.
4. **Actionable Takeaways** -- What can someone do with this information?
5. **Questions Raised** -- What questions does this content raise or leave unanswered?{focus_instruction}
"""

    return output


@mcp.tool()
def list_available_transcripts(url: str) -> str:
    """
    List all available transcript languages for a YouTube video.
    Useful when the default English transcript isn't available.

    Args:
        url: YouTube URL or video ID

    Returns:
        List of available transcript languages.
    """
    video_id = extract_video_id(url)
    if not video_id:
        return f"Error: Could not extract a valid YouTube video ID from: {url}"

    try:
        ytt_api = YouTubeTranscriptApi()
        transcript_list = ytt_api.list(video_id)

        lines = [
            f"## Available Transcripts",
            f"**Video:** https://www.youtube.com/watch?v={video_id}",
            "",
        ]

        for t in transcript_list:
            kind = "Auto-generated" if t.is_generated else "Manual"
            lines.append(f"- **{t.language}** (`{t.language_code}`) -- {kind}")

        if not lines[3:]:
            lines.append("No transcripts available for this video.")

        return "\n".join(lines)

    except VideoUnavailable:
        return "Error: Video is unavailable or does not exist."
    except Exception as e:
        return f"Error: {str(e)}"


if __name__ == "__main__":
    mcp.run()
