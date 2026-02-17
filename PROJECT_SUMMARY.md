# Project Summary

## YouTube Transcript MCP Server

**Purpose:** Enables AI assistants (Claude) to "watch" YouTube videos by extracting and analyzing transcripts via the Model Context Protocol.

**Status:** Production-ready with age-restricted video support.

**Version:** 2.0.0 (yt-dlp fallback release)

### What Changed (v2.0)
The original server used `youtube-transcript-api` exclusively, which fails on age-restricted videos due to broken cookie authentication. v2.0 adds an automatic fallback using the yt-dlp Python API with `ignore_no_formats_error=True` and browser cookie support, making age-restricted videos accessible without any user intervention.

### Key Metrics
- **3 MCP tools** exposed to clients
- **2 backends** (youtube-transcript-api + yt-dlp Python API fallback)
- **51 unit tests** all passing
- **E2E verified** on both normal and age-restricted videos
- **0 external API keys** required

### Dependencies
| Package | Version | Purpose |
|---|---|---|
| mcp[cli] | >=1.0.0 | MCP server framework |
| youtube-transcript-api | >=0.6.1 | Primary transcript extraction |
| yt-dlp | >=2025.5.22 | Fallback for age-restricted videos (Python API) |

### Known Limitations
1. Age-restricted fallback requires a logged-in browser on the same machine
2. Not suitable for cloud/serverless deployment (cookie auth is local)
3. Auto-generated captions may have transcription errors
4. youtube-transcript-api cookie auth is broken upstream (no ETA for fix)
