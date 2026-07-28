import unittest

from models import TranscriptSegment
from qa_pairing import map_answers


class MapAnswersTests(unittest.TestCase):
    def test_splits_full_name_without_inventing_missing_parts(self):
        answers = map_answers(
            (TranscriptSegment(0, 4, "Can you give me your full name? Daniel Robert Fernandez."),)
        )

        self.assertEqual(answers["First Name"], "Daniel")
        self.assertEqual(answers["Middle Name"], "Robert")
        self.assertEqual(answers["Last Name"], "Fernandez")

    def test_expands_city_region_country_from_a_clear_location_answer(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    4,
                    "Which city do you live in? Calgary, Alberta, Canada.",
                ),
            )
        )

        self.assertEqual(answers["Location City"], "Calgary")
        self.assertEqual(answers["Location State/County/Province"], "Alberta")
        self.assertEqual(answers["Location Country"], "Canada")

    def test_expands_a_complete_street_address(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    8,
                    "What's your street address? 1420 Wellington Crescent. "
                    "Is there a unit or apartment number? Unit six. "
                    "Postal code? R3M 0A4.",
                ),
            )
        )

        self.assertEqual(answers["Location Street Address"], "1420 Wellington Crescent")
        self.assertEqual(answers["Location Suite/Apt #"], "Unit 6")
        self.assertEqual(answers["Location Postal/Zip code"], "R3M 0A4")

    def test_does_not_infer_hsv_from_a_standalone_follow_up(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    6,
                    "Would you be open to a partner who does? "
                    "I'd want to talk to a doctor first, so maybe.",
                ),
            )
        )

        self.assertNotIn("MAY be accepting of partner with HSV", answers)
        self.assertNotIn("Are you accepting of a partner with HSV?", answers)

    def test_records_maybe_hsv_when_the_immediate_context_mentions_hsv(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    6,
                    "Does partner have to be accepting of HSV? "
                    "Would you be open to a partner who does? "
                    "I'd want to talk to a doctor first, so maybe.",
                ),
            )
        )

        self.assertEqual(
            answers["MAY be accepting of partner with HSV"],
            "Maybe - wants medical advice first",
        )

    def test_does_not_apply_earlier_hsv_context_to_a_later_standalone_follow_up(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    9,
                    "Does partner have to be accepting of HSV? "
                    "Would you be open to a partner who does? Maybe. "
                    "Would you be open to a partner who does? Maybe.",
                ),
            )
        )

        self.assertNotIn("MAY be accepting of partner with HSV", answers)

    def test_preserves_terminal_punctuation_in_narrative_answers(self):
        answers = map_answers(
            (TranscriptSegment(0, 4, "Most attractive personality traits? Someone who listens."),)
        )

        self.assertEqual(answers["Most attractive personality traits?"], "Someone who listens.")

    def test_does_not_create_a_business_phone_without_a_number(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    6,
                    "Work number? I do, but please don't call it.",
                ),
            )
        )

        self.assertNotIn("Bus. phone (do NOT call)", answers)

    def test_preserves_phone_text_when_the_number_has_an_extension_or_extra_digits(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    6,
                    "Cell phone? 1 (204) 555-1212 ext 9. "
                    "Work number? 12045551212.",
                ),
            )
        )

        self.assertEqual(answers["Cell phone"], "1 (204) 555-1212 ext 9.")
        self.assertEqual(answers["Bus. phone (do NOT call)"], "12045551212.")

    def test_accepts_an_explicit_spoken_age_phrase(self):
        answers = map_answers(
            (TranscriptSegment(0, 4, "How old are you? I'm 35 years old."),)
        )

        self.assertEqual(answers["Age"], 35)

    def test_accepts_i_am_as_an_explicit_spoken_age_phrase(self):
        answers = map_answers(
            (TranscriptSegment(0, 4, "How old are you? I am 35 years old."),)
        )

        self.assertEqual(answers["Age"], 35)

    def test_trims_terminal_punctuation_for_explicit_scalar_headers(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    6,
                    "What is your gender? Woman. What is your ethnicity? Metis. "
                    "What is your height? 5 foot 8. What is your weight? 150 pounds.",
                ),
            )
        )

        self.assertEqual(answers["Gender"], "Woman")
        self.assertEqual(answers["Ethnicity"], "Metis")
        self.assertEqual(answers["Height"], "5 foot 8")
        self.assertEqual(answers["Weight"], "150 pounds")

    def test_trims_terminal_punctuation_for_categorical_and_contact_scalars(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    6,
                    "Would you relocate? No. Call until? 5 PM. "
                    "Do you have children? No.",
                ),
            )
        )

        self.assertEqual(answers["Would you relocate?"], "No")
        self.assertEqual(answers["Call until"], "5 PM")
        self.assertEqual(answers["Do you have children?"], "No")

    def test_keeps_preferred_age_range_and_explicit_younger_older_description(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    5,
                    "Preferred age in partner? 35 to 45, up to five years younger or five years older.",
                ),
            )
        )

        self.assertEqual(answers["Preferred age in partner"], "35 to 45, up to five years younger or five years older")
        self.assertEqual(
            answers["Preferred age in partner (- years younger to + years older)"],
            "up to five years younger or five years older",
        )

    def test_expands_education_only_when_degree_major_and_minor_are_spoken(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    5,
                    "Highest education level completed? Bachelor of Science degree in Biology, minor in Chemistry.",
                ),
            )
        )

        self.assertEqual(answers["Degree"], "Bachelor of Science degree")
        self.assertEqual(answers["Major"], "Biology")
        self.assertEqual(answers["Minor"], "Chemistry")


if __name__ == "__main__":
    unittest.main()
