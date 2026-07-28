import unittest

from models import QuestionRule, TranscriptSegment
from qa_pairing import pair_raw_answers
from speaker_assignment import find_question_occurrences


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

    def test_does_not_detect_age_inside_candidate_word_marriage(self):
        segments = (
            TranscriptSegment(0.0, 3.0, "What is your marital status? My marriage is happy."),
        )

        answers = pair_raw_answers(segments)

        self.assertEqual(answers["Marital status"], "My marriage is happy.")
        self.assertNotIn("Age", answers)

    def test_normalizes_curly_apostrophes_and_whitespace_without_moving_offsets(self):
        text = "What’s\tyour  name? Answer"
        rules = (QuestionRule("name", (r"What's\s+your\s+name\?",)),)

        occurrences = find_question_occurrences((TranscriptSegment(0.0, 1.0, text),), rules)

        self.assertEqual(len(occurrences), 1)
        self.assertEqual((occurrences[0].start_offset, occurrences[0].end_offset), (0, 18))

    def test_selects_the_longest_prompt_when_aliases_start_together(self):
        rules = (
            QuestionRule("short", (r"favorite food",)),
            QuestionRule("long", (r"favorite food or restaurant type",)),
        )

        occurrences = find_question_occurrences(
            (TranscriptSegment(0.0, 1.0, "Favorite food or restaurant type?"),), rules
        )

        self.assertEqual(tuple(item.key for item in occurrences), ("long",))

    def test_rejects_overlapping_prompt_matches(self):
        rules = (
            QuestionRule("outer", (r"abcdef",)),
            QuestionRule("inner", (r"bcde",)),
        )

        occurrences = find_question_occurrences(
            (TranscriptSegment(0.0, 1.0, "abcdef"),), rules
        )

        self.assertEqual(tuple(item.key for item in occurrences), ("outer",))

    def test_does_not_detect_an_alias_phrase_mid_sentence_in_candidate_speech(self):
        rules = (QuestionRule("Age", (r"what\s+age",)),)
        text = "What is your marital status? At what age did you start working?"

        occurrences = find_question_occurrences((TranscriptSegment(0.0, 1.0, text),), rules)

        self.assertEqual(occurrences, ())

    def test_detects_a_full_prompt_without_terminal_punctuation(self):
        segments = (
            TranscriptSegment(0.0, 2.0, "How old are you 42."),
        )

        self.assertEqual(pair_raw_answers(segments)["Age"], "42.")


if __name__ == "__main__":
    unittest.main()
