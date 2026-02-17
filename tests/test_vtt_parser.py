"""Tests for VTT parsing and deduplication logic."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ytdlp_fallback import parse_vtt, _timestamp_to_seconds, _format_timestamp, _deduplicate_segments


class TestTimestampToSeconds:
    def test_zero(self):
        assert _timestamp_to_seconds("00:00:00.000") == 0.0

    def test_seconds_only(self):
        assert _timestamp_to_seconds("00:00:05.500") == 5.5

    def test_minutes_and_seconds(self):
        assert _timestamp_to_seconds("00:02:30.000") == 150.0

    def test_hours_minutes_seconds(self):
        assert _timestamp_to_seconds("01:30:00.000") == 5400.0

    def test_complex_timestamp(self):
        assert _timestamp_to_seconds("02:15:33.456") == 8133.456


class TestFormatTimestamp:
    def test_zero(self):
        assert _format_timestamp(0) == "00:00"

    def test_seconds(self):
        assert _format_timestamp(45) == "00:45"

    def test_minutes(self):
        assert _format_timestamp(125) == "02:05"

    def test_hours(self):
        assert _format_timestamp(3661) == "01:01:01"

    def test_just_under_hour(self):
        assert _format_timestamp(3599) == "59:59"

    def test_exactly_one_hour(self):
        assert _format_timestamp(3600) == "01:00:00"


class TestParseVtt:
    def test_basic_vtt(self):
        vtt = """WEBVTT

00:00:01.000 --> 00:00:04.000
Hello world

00:00:04.000 --> 00:00:07.000
This is a test
"""
        segments = parse_vtt(vtt)
        assert len(segments) == 2
        assert segments[0]["text"] == "Hello world"
        assert segments[0]["start"] == 1.0
        assert segments[0]["duration"] == 3.0
        assert segments[1]["text"] == "This is a test"

    def test_vtt_with_tags(self):
        vtt = """WEBVTT

00:00:01.000 --> 00:00:04.000
<c>Hello</c> <c>world</c>

00:00:04.000 --> 00:00:07.000
No tags here
"""
        segments = parse_vtt(vtt)
        assert segments[0]["text"] == "Hello world"

    def test_multiline_cue_takes_last_line(self):
        """YouTube auto-subs have 2-line cues: line 1 is old text, line 2 is new."""
        vtt = """WEBVTT

00:00:01.000 --> 00:00:05.000
Previous repeated text
New actual text here
"""
        segments = parse_vtt(vtt)
        assert len(segments) == 1
        assert segments[0]["text"] == "New actual text here"

    def test_single_line_cue_keeps_text(self):
        vtt = """WEBVTT

00:00:01.000 --> 00:00:05.000
Just one line
"""
        segments = parse_vtt(vtt)
        assert len(segments) == 1
        assert segments[0]["text"] == "Just one line"

    def test_empty_vtt(self):
        vtt = "WEBVTT\n\n"
        segments = parse_vtt(vtt)
        assert len(segments) == 0

    def test_html_entity_decoding(self):
        """HTML entities like &gt;&gt; should be decoded."""
        vtt = """WEBVTT

00:00:01.000 --> 00:00:04.000
&gt;&gt; Hello &amp; welcome
"""
        segments = parse_vtt(vtt)
        assert segments[0]["text"] == "Hello & welcome"

    def test_speaker_indicator_stripped(self):
        """Leading >> speaker indicators should be stripped."""
        vtt = """WEBVTT

00:00:01.000 --> 00:00:04.000
>> Paul got a tan
"""
        segments = parse_vtt(vtt)
        assert segments[0]["text"] == "Paul got a tan"

    def test_freeze_frame_cues_skipped(self):
        """Near-zero duration cues (freeze frames) should be skipped."""
        vtt = """WEBVTT

00:00:01.000 --> 00:00:04.000
Real content here

00:00:04.000 --> 00:00:04.010
Freeze frame text

00:00:04.010 --> 00:00:07.000
More real content
"""
        segments = parse_vtt(vtt)
        assert len(segments) == 2
        assert segments[0]["text"] == "Real content here"
        assert segments[1]["text"] == "More real content"

    def test_youtube_auto_sub_format(self):
        """Full YouTube auto-sub pattern with progressive reveal."""
        vtt = """WEBVTT
Kind: captions
Language: en

00:00:01.520 --> 00:00:03.270 align:start position:0%

What<00:00:01.600><c> is</c><00:00:01.760><c> cracking</c><00:00:02.159><c> chat?</c>

00:00:03.270 --> 00:00:03.280 align:start position:0%
What is cracking chat?


00:00:03.280 --> 00:00:05.910 align:start position:0%
What is cracking chat?
&gt;&gt; Paul<00:00:03.600><c> got</c><00:00:03.679><c> a</c><00:00:03.919><c> tan</c>

00:00:05.910 --> 00:00:05.920 align:start position:0%
&gt;&gt; Paul got a tan

"""
        segments = parse_vtt(vtt)
        texts = [s["text"] for s in segments]
        # Should have clean, non-duplicated text
        assert "What is cracking chat?" in texts[0]
        assert "Paul got a tan" in texts[1]
        # No HTML entities in output
        assert "&gt;" not in " ".join(texts)

    def test_deduplication_exact_match(self):
        vtt = """WEBVTT

00:00:01.000 --> 00:00:03.000
same text

00:00:02.000 --> 00:00:04.000
same text

00:00:04.000 --> 00:00:06.000
different text
"""
        segments = parse_vtt(vtt)
        assert len(segments) == 2
        assert segments[0]["text"] == "same text"
        assert segments[1]["text"] == "different text"

    def test_vtt_with_numeric_cue_ids(self):
        """Some VTT files have numeric cue identifiers before timestamps."""
        vtt = """WEBVTT

1
00:00:01.000 --> 00:00:04.000
First segment

2
00:00:04.000 --> 00:00:07.000
Second segment
"""
        segments = parse_vtt(vtt)
        assert len(segments) == 2
        assert segments[0]["text"] == "First segment"
        assert segments[1]["text"] == "Second segment"


class TestDeduplicateSegments:
    def test_empty(self):
        assert _deduplicate_segments([]) == []

    def test_no_dupes(self):
        segs = [
            {"start": 0, "duration": 2, "text": "hello"},
            {"start": 2, "duration": 2, "text": "world"},
        ]
        result = _deduplicate_segments(segs)
        assert len(result) == 2

    def test_exact_dupes(self):
        segs = [
            {"start": 0, "duration": 2, "text": "hello"},
            {"start": 1, "duration": 2, "text": "hello"},
        ]
        result = _deduplicate_segments(segs)
        assert len(result) == 1

    def test_progressive_reveal(self):
        segs = [
            {"start": 0, "duration": 2, "text": "what is"},
            {"start": 0.5, "duration": 2.5, "text": "what is cracking"},
            {"start": 1, "duration": 3, "text": "what is cracking chat"},
        ]
        result = _deduplicate_segments(segs)
        assert len(result) == 1
        assert result[0]["text"] == "what is cracking chat"

    def test_substring_skip(self):
        segs = [
            {"start": 0, "duration": 3, "text": "the quick brown fox"},
            {"start": 1, "duration": 2, "text": "quick brown"},
        ]
        result = _deduplicate_segments(segs)
        assert len(result) == 1
        assert result[0]["text"] == "the quick brown fox"
