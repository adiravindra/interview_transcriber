import unittest

from models import TranscriptSegment
from transcript_chunker import chunk_transcript


class TranscriptChunkerTests(unittest.TestCase):
    def test_renders_stable_segment_ids_and_timestamps(self):
        chunks = chunk_transcript(
            (
                TranscriptSegment(0.0, 1.25, "Good morning."),
                TranscriptSegment(61.5, 64.0, "I am 42."),
            ),
            max_characters=500,
            overlap_segments=0,
        )

        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].index, 1)
        self.assertEqual(chunks[0].segment_ids, (1, 2))
        self.assertEqual(
            chunks[0].text,
            "S0001 [00:00.000 - 00:01.250] Good morning.\n"
            "S0002 [01:01.500 - 01:04.000] I am 42.\n",
        )

    def test_keeps_complete_segments_and_overlaps_the_requested_tail(self):
        segments = tuple(
            TranscriptSegment(index, index + 0.5, f"segment-{index}")
            for index in range(5)
        )

        chunks = chunk_transcript(
            segments,
            max_characters=140,
            overlap_segments=2,
        )

        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            for segment_id in chunk.segment_ids:
                self.assertIn(f"S{segment_id:04d}", chunk.text)
        for prior, current in zip(chunks, chunks[1:]):
            expected_overlap = prior.segment_ids[-2:]
            self.assertEqual(current.segment_ids[: len(expected_overlap)], expected_overlap)
            self.assertGreater(current.segment_ids[-1], prior.segment_ids[-1])

    def test_allows_one_individually_oversized_segment(self):
        chunks = chunk_transcript(
            (TranscriptSegment(0, 1, "x" * 200),),
            max_characters=40,
            overlap_segments=0,
        )

        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].segment_ids, (1,))
        self.assertGreater(len(chunks[0].text), 40)

    def test_does_not_emit_a_duplicate_overlap_only_final_chunk(self):
        segments = tuple(
            TranscriptSegment(index, index + 0.5, f"segment-{index}")
            for index in range(3)
        )

        chunks = chunk_transcript(
            segments,
            max_characters=92,
            overlap_segments=1,
        )

        self.assertEqual(chunks[-1].segment_ids[-1], 3)
        self.assertEqual(
            len({chunk.segment_ids for chunk in chunks}),
            len(chunks),
        )

    def test_rejects_invalid_configuration_and_non_chronological_segments(self):
        with self.assertRaisesRegex(ValueError, "max_characters"):
            chunk_transcript((), max_characters=0)
        with self.assertRaisesRegex(ValueError, "overlap_segments"):
            chunk_transcript((), max_characters=100, overlap_segments=-1)
        with self.assertRaisesRegex(ValueError, "chronological"):
            chunk_transcript(
                (
                    TranscriptSegment(2, 3, "later"),
                    TranscriptSegment(1, 2, "earlier"),
                ),
                max_characters=100,
            )


if __name__ == "__main__":
    unittest.main()
