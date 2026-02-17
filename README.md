# YouTube Transcript MCP Server

A Model Context Protocol (MCP) server that extracts transcripts from YouTube videos so Claude can "watch" and analyze video content. Includes automatic fallback to yt-dlp for age-restricted videos.

## Features

- **get_transcript** -- Pull the full transcript from any YouTube video with optional timestamps
- **get_transcript_with_summary_prompt** -- Transcript + built-in analysis prompt with optional focus area
- **list_available_transcripts** -- See what languages are available for a video
- **Age-restricted video support** -- Automatic fallback to yt-dlp Python API with browser cookie authentication

## Architecture

```
                    +------------------+
                    |   MCP Client     |
                    |  (Claude, etc.)  |
                    +--------+---------+
                             |
                    +--------v---------+
                    |    server.py     |
                    |   FastMCP tools  |
                    +--------+---------+
                             |
              +--------------+--------------+
              |                             |
    +---------v----------+       +----------v----------+
    | youtube-transcript  |       |  ytdlp_fallback.py  |
    |       -api          |       |  (age-restricted)   |
    |   (primary path)    |       |                     |
    +--------------------+       +----------+----------+
                                            |
                                  +---------v---------+
                                  |   yt-dlp Python   |
                                  |   API + browser   |
                                  |   cookies         |
                                  +-------------------+
```

**Primary path:** `youtube-transcript-api` fetches captions directly via YouTube's innertube API. Fast, no auth needed for most videos.

**Fallback path:** When `AgeRestricted` is raised, `ytdlp_fallback.py` uses the yt-dlp Python API with `ignore_no_formats_error=True` to download VTT subtitles using browser cookies, then parses them into the same segment format. The `ignore_no_formats_error` flag is critical -- it allows subtitle downloads to succeed even when video format resolution fails (common with age-restricted videos).

## Setup

### 1. Install dependencies

```bash
cd youtube-mcp-server
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Verify yt-dlp is working

```bash
python -c "import yt_dlp; print(yt_dlp.version.__version__)"
```

For age-restricted videos, you need to be logged into YouTube in your browser (Chrome by default).

### 3. Configure for Claude Desktop

Add to `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS):

```json
{
  "mcpServers": {
    "youtube-transcript": {
      "command": "/full/path/to/youtube-mcp-server/.venv/bin/python",
      "args": ["/full/path/to/youtube-mcp-server/server.py"],
      "env": {}
    }
  }
}
```

### 4. Configure for Claude Code

```bash
claude mcp add youtube-transcript /full/path/to/youtube-mcp-server/.venv/bin/python /full/path/to/youtube-mcp-server/server.py
```

## Configuration

In `server.py`, you can change the default browser for cookie authentication:

```python
COOKIES_FROM_BROWSER = "chrome"  # Options: "chrome", "firefox", "safari", or None
```

Set to `None` to disable automatic yt-dlp fallback.

## Usage Examples

Once connected, you can ask Claude things like:

- "Watch this video: https://www.youtube.com/watch?v=..."
- "Get the transcript with timestamps"
- "Analyze this video with a focus on sales strategy"
- "What languages are available for this video?"

Age-restricted videos work automatically -- no special commands needed.

## Tools

### get_transcript
Basic transcript extraction.
- `url` (required) -- YouTube URL or video ID
- `language` (optional) -- Language code, default "en"
- `include_timestamps` (optional) -- Include timestamps per segment, default False

### get_transcript_with_summary_prompt
Transcript + analysis instructions for Claude.
- `url` (required) -- YouTube URL or video ID
- `language` (optional) -- Language code, default "en"
- `focus` (optional) -- Focus area for analysis

### list_available_transcripts
See available languages for a video.
- `url` (required) -- YouTube URL or video ID

## Running Tests

```bash
source .venv/bin/activate
python -m pytest tests/ -v
```

51 tests covering URL parsing, VTT parsing, deduplication, yt-dlp integration, and error handling.

## Limitations

- Age-restricted video support requires yt-dlp and a logged-in browser session on the same machine
- Cookie-based auth only works for local deployments (not cloud/serverless)
- Auto-generated captions can have transcription errors
- Very long videos produce large transcripts (be aware of token usage)
- Some videos have transcripts disabled by the creator

## Tech Stack

- Python 3.10+
- `mcp[cli]` -- Model Context Protocol server framework
- `youtube-transcript-api` -- YouTube caption extraction (primary, no API key needed)
- `yt-dlp` -- Fallback for age-restricted videos (Python API with browser cookies)
