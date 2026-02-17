"""Tests for core server functions (extract_video_id, format_timestamp, fetch_transcript)."""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server import extract_video_id, format_timestamp


class TestExtractVideoId:
    def test_standard_url(self):
        assert extract_video_id("https://www.youtube.com/watch?v=OZ19WRTu6Ys") == "OZ19WRTu6Ys"

    def test_short_url(self):
        assert extract_video_id("https://youtu.be/OZ19WRTu6Ys") == "OZ19WRTu6Ys"

    def test_embed_url(self):
        assert extract_video_id("https://youtube.com/embed/OZ19WRTu6Ys") == "OZ19WRTu6Ys"

    def test_shorts_url(self):
        assert extract_video_id("https://youtube.com/shorts/OZ19WRTu6Ys") == "OZ19WRTu6Ys"

    def test_live_url(self):
        assert extract_video_id("https://youtube.com/live/OZ19WRTu6Ys") == "OZ19WRTu6Ys"

    def test_raw_video_id(self):
        assert extract_video_id("OZ19WRTu6Ys") == "OZ19WRTu6Ys"

    def test_raw_id_with_spaces(self):
        assert extract_video_id("  OZ19WRTu6Ys  ") == "OZ19WRTu6Ys"

    def test_url_with_extra_params(self):
        assert extract_video_id("https://www.youtube.com/watch?v=OZ19WRTu6Ys&t=120s") == "OZ19WRTu6Ys"

    def test_invalid_url(self):
        assert extract_video_id("not a url") is None

    def test_empty_string(self):
        assert extract_video_id("") is None

    def test_too_short_id(self):
        assert extract_video_id("abc") is None

    def test_too_long_id(self):
        assert extract_video_id("abcdefghijklmnop") is None


class TestFormatTimestamp:
    def test_zero(self):
        assert format_timestamp(0) == "00:00"

    def test_under_minute(self):
        assert format_timestamp(45.7) == "00:45"

    def test_minutes(self):
        assert format_timestamp(125.3) == "02:05"

    def test_one_hour(self):
        assert format_timestamp(3600) == "01:00:00"

    def test_complex(self):
        assert format_timestamp(7384) == "02:03:04"
