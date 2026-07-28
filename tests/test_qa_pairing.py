import unittest

from models import TranscriptSegment
from qa_pairing import pair_raw_answers


class PairRawAnswersTests(unittest.TestCase):
    def test_splits_question_and_answer_inside_one_segment(self):
        segments = (
            TranscriptSegment(
                0.0,
                5.0,
                "Let's start with your full name, including any middle name. "
                "Alina Marija Kovac.",
            ),
        )

        self.assertEqual(
            pair_raw_answers(segments)["__full_name__"],
            "Alina Marija Kovac.",
        )

    def test_collects_a_multi_segment_answer_until_the_next_prompt(self):
        segments = (
            TranscriptSegment(0.0, 2.0, "Do you enjoy traveling? Very much."),
            TranscriptSegment(2.0, 4.0, "I've been to Japan and Italy."),
            TranscriptSegment(4.0, 6.0, "Favorite food or restaurant type? Thai."),
        )

        answers = pair_raw_answers(segments)

        self.assertEqual(
            answers["Enjoy travel?"],
            "Very much. I've been to Japan and Italy.",
        )
        self.assertEqual(answers["Favorite type of food/restaurant"], "Thai.")

    def test_keeps_unasked_fields_out_of_the_mapping(self):
        segments = (
            TranscriptSegment(0.0, 2.0, "How old are you? 42."),
        )

        answers = pair_raw_answers(segments)

        self.assertEqual(answers["Age"], "42.")
        self.assertNotIn("Eye colour", answers)

    def test_routes_contextual_follow_up_to_comments_field(self):
        segments = (
            TranscriptSegment(
                0.0,
                8.0,
                "Favorite food or restaurant type? Mediterranean. "
                "Anything to add there? I have a shellfish allergy.",
            ),
        )

        answers = pair_raw_answers(segments)

        self.assertEqual(
            answers["Favorite type of food/restaurant"],
            "Mediterranean.",
        )
        self.assertEqual(
            answers["Favorite food/restaurants - Comments"],
            "I have a shellfish allergy.",
        )

    def test_removes_only_known_trailing_interviewer_acknowledgements(self):
        segments = (
            TranscriptSegment(
                0.0,
                9.0,
                "Do you enjoy traveling? Enormously. That's useful. "
                "Favorite food or restaurant type? Mediterranean.",
            ),
        )

        answers = pair_raw_answers(segments)

        self.assertEqual(answers["Enjoy travel?"], "Enormously.")


if __name__ == "__main__":
    unittest.main()
