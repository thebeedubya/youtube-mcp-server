# Development Plan

## Phase 1: yt-dlp Fallback (COMPLETED)

### Problem
`youtube-transcript-api` v1.2.4 cannot access age-restricted YouTube videos. Cookie authentication is broken with no fix ETA.

### Solution
Added `ytdlp_fallback.py` as a secondary backend that uses the yt-dlp Python API with browser cookie authentication and `ignore_no_formats_error=True` to bypass video format resolution failures.

### Changes Made
- **`ytdlp_fallback.py`** (new) -- yt-dlp Python API integration and VTT parser
  - `parse_vtt()` -- Parses WebVTT content into transcript segments with full cleanup (HTML entities, freeze frames, progressive reveal, speaker indicators)
  - `_deduplicate_segments()` -- Removes overlapping auto-sub repetitions
  - `fetch_transcript_ytdlp()` -- Uses `yt_dlp.YoutubeDL` Python API, reads VTT output, returns standard format
- **`server.py`** (modified) -- Added `AgeRestricted` catch in `fetch_transcript()` that triggers fallback
- **`requirements.txt`** (modified) -- Added `yt-dlp>=2025.5.22`
- **`tests/`** (new) -- 51 unit tests covering parsing, fallback, error handling

### Key Technical Discovery
During E2E testing, the initial subprocess-based approach failed because yt-dlp exits non-zero when it can't resolve video formats (YouTube n-parameter challenge). Subtitles were being downloaded but never written to disk. The fix was switching to the Python API with `ignore_no_formats_error=True`, which lets subtitle downloads complete independently of video format resolution.

### Acceptance Criteria
- [x] Non-age-restricted videos still use fast youtube-transcript-api path
- [x] Age-restricted videos automatically fall back to yt-dlp
- [x] VTT parsing handles auto-generated subtitle quirks (dedup, tags, progressive reveal, HTML entities, freeze frames, speaker indicators)
- [x] Graceful errors when yt-dlp is not installed
- [x] All 51 tests pass
- [x] E2E verified: normal video (Rick Astley, 61 segments) + age-restricted video (Midsbusters, 712 segments)

---

## Phase 2: Future Enhancements (PLANNED)

### 2a. Cookie file support
Allow passing a `cookies.txt` file path instead of `--cookies-from-browser` for headless/server deployments.

### 2b. Whisper fallback
For videos with no captions at all, download audio via yt-dlp and transcribe with OpenAI Whisper. This is the "last resort" path.

### 2c. Caching layer
Cache transcripts locally to avoid re-fetching. Key by `(video_id, language)`. TTL of 24h for auto-generated subs, indefinite for manual subs.

### 2d. Monitor youtube-transcript-api
When the library re-enables cookie authentication, the yt-dlp fallback becomes unnecessary for most cases. Monitor releases at https://github.com/jdepoix/youtube-transcript-api/releases.

---

## Alternatives Considered

| Approach | Verdict | Reason |
|---|---|---|
| yt-dlp Python API | **SELECTED** | Reliable, `ignore_no_formats_error` solves the format resolution blocker |
| yt-dlp subprocess | Attempted, failed | Non-zero exit code on format errors prevents VTT file from being written |
| Playwright browser automation | Rejected | Too slow, fragile DOM selectors, heavy dependency |
| YouTube Data API v3 | Rejected | Cannot download captions for third-party videos |
| pytube | Rejected | Unmaintained, age-restriction support broken |
| Direct innertube API | Rejected | Would be reimplementing youtube-transcript-api |
