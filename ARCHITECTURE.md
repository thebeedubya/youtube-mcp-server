# Architecture

## Overview

The YouTube Transcript MCP Server is a Python-based Model Context Protocol server that provides YouTube transcript extraction as tools for AI assistants. It uses a dual-backend strategy to maximize video coverage.

## Component Diagram

```
+-----------------------------------------------------------+
|                      MCP Client                           |
|                (Claude Desktop / Code)                    |
+-----------------------------+-----------------------------+
                              | MCP Protocol (stdio)
+-----------------------------v-----------------------------+
|                     server.py                             |
|  +-----------------------------------------------------+ |
|  |              FastMCP Tool Layer                      | |
|  |  - get_transcript()                                 | |
|  |  - get_transcript_with_summary_prompt()             | |
|  |  - list_available_transcripts()                     | |
|  +------------------------+----------------------------+ |
|                           |                              |
|  +------------------------v----------------------------+ |
|  |            fetch_transcript()                       | |
|  |  Orchestrator: tries primary, falls back            | |
|  +--------+---------------------------+---------------+ |
|           |                           |                  |
|  +--------v----------+    +-----------v--------------+  |
|  |  Primary Path     |    |    Fallback Path         |  |
|  |  youtube-         |    |    ytdlp_fallback.py     |  |
|  |  transcript-api   |    |                          |  |
|  |                   |    |  fetch_transcript_ytdlp()|  |
|  |  Direct HTTP      |    |  - yt_dlp Python API     |  |
|  |  to YouTube       |    |  - VTT file I/O          |  |
|  |  innertube API    |    |  - parse_vtt()           |  |
|  +-------------------+    +--------------------------+  |
+-----------------------------------------------------------+
```

**Primary path:** `youtube-transcript-api` fetches captions directly via YouTube's innertube API. Fast, no auth needed for most videos.

**Fallback path:** When `AgeRestricted` is raised, `ytdlp_fallback.py` uses the yt-dlp Python API (`import yt_dlp`) with `ignore_no_formats_error=True` and browser cookie authentication to download VTT subtitles, then parses them into the same segment format.

## Data Flow

### Normal Video (no age restriction)
1. MCP client calls tool (e.g., `get_transcript`)
2. `server.py` extracts video ID from URL
3. `fetch_transcript()` calls `YouTubeTranscriptApi.fetch()`
4. Transcript segments are formatted into a standard dict
5. Tool formats output as markdown text and returns to client

### Age-Restricted Video
1. Steps 1-3 same as above
2. `YouTubeTranscriptApi.fetch()` raises `AgeRestricted`
3. `fetch_transcript()` catches and calls `fetch_transcript_ytdlp()`
4. yt-dlp Python API runs with `cookiesfrombrowser=("chrome",)` and `ignore_no_formats_error=True`
5. VTT subtitle file is written to a temp directory
6. `parse_vtt()` extracts segments with full cleanup:
   - Strips VTT timing/positioning tags
   - Decodes HTML entities (`&gt;&gt;` -> `>>`)
   - Skips freeze-frame cues (near-zero duration)
   - Takes only the new text line from 2-line auto-sub cues (line 1 is repeated previous text)
   - Strips `>>` speaker indicator prefixes
   - Deduplicates overlapping/progressive-reveal segments
7. Returns same dict format as primary path -- tools are unaware of which backend was used

## File Structure

```
youtube-mcp-server/
├── server.py              # MCP server entry point, tool definitions
├── ytdlp_fallback.py      # yt-dlp fallback module (Python API, VTT parsing)
├── requirements.txt       # Python dependencies
├── SKILL.md               # Claude skill definition for auto-triggering
├── README.md              # User-facing documentation
├── ARCHITECTURE.md        # This file
├── DEV_PLAN.md            # Development plan and roadmap
├── PROJECT_SUMMARY.md     # Executive summary
├── tests/
│   ├── test_server.py          # Tests for URL extraction, timestamp formatting
│   ├── test_vtt_parser.py      # Tests for VTT parsing and deduplication
│   └── test_ytdlp_fallback.py  # Tests for yt-dlp integration (mocked)
└── summaries/             # LLM-consumable JSON summaries
    ├── project_summary.json
    ├── architecture.json
    ├── dev_plan.json
    └── test_results.json
```

## Key Design Decisions

### 1. Python API with `ignore_no_formats_error`
We use yt-dlp's Python API (`import yt_dlp`) rather than shelling out via subprocess. The critical discovery during development was that age-restricted videos often fail YouTube's n-parameter challenge (requiring a JS runtime), which causes yt-dlp to error on video format resolution. Setting `ignore_no_formats_error=True` allows subtitle downloads to succeed even when video formats can't be resolved. This flag was not available via simple CLI usage without also accepting a non-zero exit code.

### 2. VTT format over other subtitle formats
- VTT is the most widely supported format on YouTube
- Simpler to parse than SRT (no cue numbering requirements)
- yt-dlp reliably produces VTT for both manual and auto-generated subs

### 3. YouTube auto-sub VTT cleanup pipeline
YouTube's auto-generated VTT has several quirks that require dedicated handling:
- **Progressive reveal:** Each cue builds on the previous one with overlapping text
- **Two-line cues:** Line 1 repeats previous text, line 2 is the new content
- **Freeze-frame cues:** Near-zero duration (0.01s) cues that just hold text on screen
- **Blank spacer lines:** Empty lines between timestamp and text content
- **HTML entities:** `&gt;&gt;` for speaker changes instead of raw `>>`
- **Speaker indicators:** `>>` prefixes on new speaker lines

The `parse_vtt()` function handles all of these, and `_deduplicate_segments()` catches any remaining overlaps.

### 4. Transparent fallback
The fallback is invisible to the MCP tool layer. `fetch_transcript()` returns the same dict format regardless of which backend produced it. The only difference is a `"source": "yt-dlp"` key in the fallback response for debugging.
