---
name: youtube-watcher
description: Use this skill whenever a user shares a YouTube URL or asks you to watch, review, analyze, or learn from a YouTube video. Triggers include phrases like "watch this video", "check out this video", "what does this video say", or any message containing a youtube.com or youtu.be link. Also use when the user references a video they want summarized, transcribed, or analyzed for specific insights.
---

# YouTube Watcher

When a user shares a YouTube video link or asks you to "watch" a video, use the `youtube-transcript` MCP server tools to extract and analyze the video content.

## Workflow

1. **Detect the intent.** The user pastes a YouTube URL or says something like "go watch this", "check this out", "what's this video about", etc.

2. **Extract the transcript.** Use `get_transcript_with_summary_prompt` for the best default experience. If the user specified a particular focus or context, pass it in the `focus` parameter.

   Good focus values based on context clues:
   - User is asking about business content -> `focus: "business strategy and actionable takeaways"`
   - User is asking about technical content -> `focus: "technical architecture and implementation details"`
   - User is in a sales context -> `focus: "sales methodology and customer engagement"`
   - Cannabis/cultivation content -> `focus: "cultivation technology and grower insights"`
   - General or unclear -> leave `focus` empty, the default analysis prompt covers it

3. **If transcript extraction fails:**
   - Age-restricted videos are handled automatically via yt-dlp fallback (no action needed)
   - Try `list_available_transcripts` to see if a different language is available
   - If no transcripts exist, let the user know the video doesn't have captions enabled
   - Suggest the user paste a manual transcript if they have one

4. **Analyze and respond.** Follow the analysis instructions returned by the tool. Present your findings conversationally, not as a rigid template. Adapt to the user's tone and what they seem to care about.

5. **Be ready for follow-ups.** The user may ask deeper questions about the content. You have the full transcript in context, so answer from it directly.

## Tool Reference

The `youtube-transcript` MCP server provides three tools:

| Tool | When to use |
|------|------------|
| `get_transcript_with_summary_prompt` | Default choice. Returns transcript + analysis prompt. Use the `focus` param to steer analysis. |
| `get_transcript` | When user just wants raw text, or wants timestamps for reference. Set `include_timestamps: true` for timestamped output. |
| `list_available_transcripts` | When transcript fetch fails or user asks about available languages. |

## Examples

**User says:** "Go watch this video https://youtube.com/watch?v=abc123"
**Action:** Call `get_transcript_with_summary_prompt` with the URL, no focus. Analyze and present findings.

**User says:** "Watch this and tell me what's relevant for our sales team https://youtu.be/xyz789"
**Action:** Call `get_transcript_with_summary_prompt` with `focus: "sales strategy, pipeline management, and customer engagement tactics"`

**User says:** "Can you pull the transcript from this with timestamps? https://youtube.com/watch?v=def456"
**Action:** Call `get_transcript` with `include_timestamps: true`

**User says:** "I can't get the transcript from this video"
**Action:** Call `list_available_transcripts` to check what's available, then try with the right language code.

## Response Style

- Lead with what the video is about in 1-2 sentences
- Hit the key points without making it feel like a book report
- Call out anything surprising, contrarian, or particularly useful
- If there are clear action items, surface them
- Keep it natural -- match the user's energy and context
