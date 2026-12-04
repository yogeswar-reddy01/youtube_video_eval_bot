import unittest
from unittest.mock import patch

from youtube_transcript_api import TranscriptsDisabled

from service.transcript_service import TranscriptService


class TranscriptServiceTests(unittest.TestCase):
    @patch("service.transcript_service.YouTubeTranscriptApi")
    def test_disabled_captions_raise_a_clear_error(self, api):
        api.return_value.fetch.side_effect = TranscriptsDisabled("video-id")

        with self.assertRaisesRegex(ValueError, "Captions are disabled"):
            TranscriptService().get_video_transcript("video-id")

    def test_transcript_is_split_into_timestamped_short_chunks(self):
        transcript = [
            {"text": "word", "start": index, "end": index + 0.5}
            for index in range(81)
        ]

        docs = TranscriptService().transcript_to_documents(transcript, "video-id")

        self.assertEqual(len(docs), 3)
        self.assertEqual(
            [doc.metadata["start_time"] for doc in docs],
            [0, 40, 80],
        )
        self.assertTrue(all(doc.metadata["chunk_version"] == 2 for doc in docs))


if __name__ == "__main__":
    unittest.main()
