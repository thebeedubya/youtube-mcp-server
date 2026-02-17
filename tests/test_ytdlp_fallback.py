"""Tests for yt-dlp fallback integration (mocked yt-dlp Python API)."""

import sys
import os
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ytdlp_fallback import fetch_transcript_ytdlp

SAMPLE_VTT = """WEBVTT
Kind: captions
Language: en

00:00:00.000 --> 00:00:03.000
what is cracking chat

00:00:03.000 --> 00:00:05.500
Paul got a tan and we're back

00:00:05.500 --> 00:00:09.000
today Midsbusters is back dude
"""


def _setup_vtt_in_tmpdir(mock_tmpdir, vtt_content=SAMPLE_VTT, filename="test.en.vtt"):
    """Helper to set up a mock tmpdir with a VTT file."""
    tmpdir_path = "/tmp/test_ytdlp"
    mock_tmpdir.return_value.__enter__ = MagicMock(return_value=tmpdir_path)
    mock_tmpdir.return_value.__exit__ = MagicMock(return_value=False)
    return tmpdir_path, filename


class TestFetchTranscriptYtdlp:
    @patch("ytdlp_fallback.tempfile.TemporaryDirectory")
    def test_successful_fetch(self, mock_tmpdir):
        """Test successful subtitle extraction with mocked yt-dlp."""
        tmpdir_path, filename = _setup_vtt_in_tmpdir(mock_tmpdir)

        mock_ydl_instance = MagicMock()
        mock_ydl_class = MagicMock()
        mock_ydl_class.return_value.__enter__ = MagicMock(return_value=mock_ydl_instance)
        mock_ydl_class.return_value.__exit__ = MagicMock(return_value=False)

        with patch("ytdlp_fallback.os.listdir", return_value=[filename]):
            with patch("builtins.open", create=True) as mock_open:
                mock_open.return_value.__enter__ = MagicMock(
                    return_value=MagicMock(read=MagicMock(return_value=SAMPLE_VTT))
                )
                mock_open.return_value.__exit__ = MagicMock(return_value=False)

                import yt_dlp
                with patch.object(yt_dlp, "YoutubeDL", mock_ydl_class):
                    result = fetch_transcript_ytdlp("OZ19WRTu6Ys", cookies_from_browser="chrome")

        assert result["success"] is True
        assert result["video_id"] == "OZ19WRTu6Ys"
        assert result["source"] == "yt-dlp"
        assert result["segment_count"] == 3
        assert "cracking" in result["full_text"]

    def test_ytdlp_not_installed(self):
        """Test graceful error when yt-dlp package is not importable."""
        import importlib
        import ytdlp_fallback

        # Temporarily make yt_dlp unimportable
        with patch.dict("sys.modules", {"yt_dlp": None}):
            # Need to reload to trigger the ImportError path
            # Instead, directly test by mocking the import inside the function
            with patch("builtins.__import__", side_effect=ImportError("No module named 'yt_dlp'")):
                result = fetch_transcript_ytdlp("OZ19WRTu6Ys")
                assert result["success"] is False
                assert "not installed" in result["error"]

    @patch("ytdlp_fallback.tempfile.TemporaryDirectory")
    def test_ytdlp_download_error(self, mock_tmpdir):
        """Test handling of yt-dlp DownloadError."""
        tmpdir_path, _ = _setup_vtt_in_tmpdir(mock_tmpdir)

        import yt_dlp
        mock_ydl_instance = MagicMock()
        mock_ydl_instance.download.side_effect = yt_dlp.utils.DownloadError("some error")
        mock_ydl_class = MagicMock()
        mock_ydl_class.return_value.__enter__ = MagicMock(return_value=mock_ydl_instance)
        mock_ydl_class.return_value.__exit__ = MagicMock(return_value=False)

        with patch.object(yt_dlp, "YoutubeDL", mock_ydl_class):
            result = fetch_transcript_ytdlp("OZ19WRTu6Ys", cookies_from_browser="chrome")

        assert result["success"] is False
        assert "yt-dlp failed" in result["error"]

    @patch("ytdlp_fallback.tempfile.TemporaryDirectory")
    def test_sign_in_required_no_cookies(self, mock_tmpdir):
        """Test that Sign in error suggests browser cookies."""
        tmpdir_path, _ = _setup_vtt_in_tmpdir(mock_tmpdir)

        import yt_dlp
        mock_ydl_instance = MagicMock()
        mock_ydl_instance.download.side_effect = yt_dlp.utils.DownloadError(
            "Sign in to confirm your age"
        )
        mock_ydl_class = MagicMock()
        mock_ydl_class.return_value.__enter__ = MagicMock(return_value=mock_ydl_instance)
        mock_ydl_class.return_value.__exit__ = MagicMock(return_value=False)

        with patch.object(yt_dlp, "YoutubeDL", mock_ydl_class):
            result = fetch_transcript_ytdlp("OZ19WRTu6Ys", cookies_from_browser=None)

        assert result["success"] is False
        assert "browser cookies" in result["error"]

    @patch("ytdlp_fallback.tempfile.TemporaryDirectory")
    def test_no_vtt_file_found(self, mock_tmpdir):
        """Test error when yt-dlp succeeds but no VTT file produced."""
        tmpdir_path, _ = _setup_vtt_in_tmpdir(mock_tmpdir)

        import yt_dlp
        mock_ydl_instance = MagicMock()
        mock_ydl_class = MagicMock()
        mock_ydl_class.return_value.__enter__ = MagicMock(return_value=mock_ydl_instance)
        mock_ydl_class.return_value.__exit__ = MagicMock(return_value=False)

        with patch.object(yt_dlp, "YoutubeDL", mock_ydl_class):
            with patch("ytdlp_fallback.os.listdir", return_value=["video.mp4"]):
                result = fetch_transcript_ytdlp("OZ19WRTu6Ys", cookies_from_browser="chrome")

        assert result["success"] is False
        assert "No subtitles found" in result["error"]


class TestYtdlpOptionsConstruction:
    @patch("ytdlp_fallback.tempfile.TemporaryDirectory")
    def test_cookies_option_included(self, mock_tmpdir):
        """Verify cookiesfrombrowser is set when specified."""
        tmpdir_path, _ = _setup_vtt_in_tmpdir(mock_tmpdir)

        import yt_dlp
        captured_opts = {}
        original_init = yt_dlp.YoutubeDL.__init__

        mock_ydl_instance = MagicMock()
        mock_ydl_instance.download.side_effect = yt_dlp.utils.DownloadError("test")

        def capture_init(self, opts=None):
            captured_opts.update(opts or {})

        mock_ydl_class = MagicMock()
        mock_ydl_class.return_value.__enter__ = MagicMock(return_value=mock_ydl_instance)
        mock_ydl_class.return_value.__exit__ = MagicMock(return_value=False)

        with patch.object(yt_dlp, "YoutubeDL", mock_ydl_class):
            fetch_transcript_ytdlp("test123abcd", cookies_from_browser="firefox")

        # Check the opts dict passed to YoutubeDL constructor
        call_args = mock_ydl_class.call_args
        opts = call_args[0][0] if call_args[0] else call_args[1].get("params", {})
        assert opts.get("cookiesfrombrowser") == ("firefox",)

    @patch("ytdlp_fallback.tempfile.TemporaryDirectory")
    def test_no_cookies_option_when_none(self, mock_tmpdir):
        """Verify cookiesfrombrowser is not set when not specified."""
        tmpdir_path, _ = _setup_vtt_in_tmpdir(mock_tmpdir)

        import yt_dlp
        mock_ydl_instance = MagicMock()
        mock_ydl_instance.download.side_effect = yt_dlp.utils.DownloadError("test")
        mock_ydl_class = MagicMock()
        mock_ydl_class.return_value.__enter__ = MagicMock(return_value=mock_ydl_instance)
        mock_ydl_class.return_value.__exit__ = MagicMock(return_value=False)

        with patch.object(yt_dlp, "YoutubeDL", mock_ydl_class):
            fetch_transcript_ytdlp("test123abcd", cookies_from_browser=None)

        call_args = mock_ydl_class.call_args
        opts = call_args[0][0] if call_args[0] else call_args[1].get("params", {})
        assert "cookiesfrombrowser" not in opts
