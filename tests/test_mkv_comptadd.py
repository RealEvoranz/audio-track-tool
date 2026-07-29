import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from mkv_comptadd import (
    AudioTrack,
    MkvFileInfo,
    Options,
    select_best_source_track,
    get_language_display_name,
    format_track_title,
    build_ffmpeg_command,
    find_mkv_files
)

class TestMkvComptadd(unittest.TestCase):

    def setUp(self):
        self.track_truehd = AudioTrack(
            index=1,
            audio_index=0,
            codec_name="truehd",
            channels=8,
            channel_layout="7.1",
            language="eng",
            title="Surround 7.1 TrueHD",
            is_default=True,
            is_forced=False,
            has_comptadd_tag=False
        )

        self.track_ac3 = AudioTrack(
            index=2,
            audio_index=1,
            codec_name="ac3",
            channels=6,
            channel_layout="5.1",
            language="eng",
            title="Compatibility AC-3 (comptadd)",
            is_default=False,
            is_forced=False,
            has_comptadd_tag=True
        )

    def test_language_display_name(self):
        self.assertEqual(get_language_display_name("eng"), "English")
        self.assertEqual(get_language_display_name("fre"), "French")
        self.assertEqual(get_language_display_name("und"), "")

    def test_format_track_title(self):
        title_eac3 = format_track_title(self.track_truehd, "eac3", 6)
        self.assertEqual(title_eac3, "English (E-AC-3 5.1) (comptadd)")

        title_ac3 = format_track_title(self.track_truehd, "ac3", 6)
        self.assertEqual(title_ac3, "English (AC-3 5.1) (comptadd)")

    def test_select_best_source_track(self):
        best = select_best_source_track([self.track_ac3, self.track_truehd])
        # Should prefer non-comptadd, higher channel, TrueHD track
        self.assertEqual(best, self.track_truehd)

    def test_build_ffmpeg_command(self):
        mkv_info = MkvFileInfo(
            path=Path("/tmp/sample.mkv"),
            filename="sample.mkv",
            audio_tracks=[self.track_truehd],
            has_existing_comptadd=False,
            best_source_track=self.track_truehd
        )
        options = Options(
            folder_path=Path("/tmp"),
            recursive=False,
            add_eac3=True,
            add_ac3=True,
            eac3_bitrate="640k",
            ac3_bitrate="640k",
            skip_existing_comptadd=True,
            dry_run=False
        )

        cmd = build_ffmpeg_command(mkv_info, Path("/tmp/sample.tmp.mkv"), options)

        self.assertIn("ffmpeg", cmd[0])
        self.assertIn("-c", cmd)
        self.assertIn("copy", cmd)
        # Verify metadata titling with (comptadd)
        self.assertTrue(any("English (E-AC-3 5.1) (comptadd)" in arg for arg in cmd))
        self.assertTrue(any("English (AC-3 5.1) (comptadd)" in arg for arg in cmd))

if __name__ == "__main__":
    unittest.main()
