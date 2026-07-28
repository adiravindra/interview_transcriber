import unittest

from models import TranscriptSegment
from qa_pairing import map_answers


class MapAnswersTests(unittest.TestCase):
    def test_keeps_supplied_interview_transitions_out_of_answers(self):
        answers = map_answers(
            (
                TranscriptSegment(77.4, 79.76, "Would you relocate for the right person?"),
                TranscriptSegment(79.76, 85.52, "Maybe, Edmonton or Vancouver. Nothing further than that because of my daughter."),
                TranscriptSegment(127.36, 132.52, "Do you smoke or drink? Non-smoker. I have a glass of wine on weekends. That's it."),
                TranscriptSegment(133.72, 137.28, "Let's talk about what you enjoy. Which areas interest you?"),
                TranscriptSegment(137.28, 141.56, "Music, travel, and food. Anything to do with cooking, really."),
                TranscriptSegment(232.26, 235.56, "Do you want more children? No, two is plenty. Any pets? A rescue dog, Bruno."),
                TranscriptSegment(390.54, 396.7, "And finally, what are you actually looking for here? A long-term partnership. I'm not looking to date around."),
                TranscriptSegment(399.7, 402.18, "That's clear, and that's genuinely helpful."),
            )
        )

        self.assertEqual(
            answers["Would you relocate?"],
            "Maybe, Edmonton or Vancouver. Nothing further than that because of my daughter.",
        )
        self.assertEqual(
            answers["Smoker - Drinker"],
            "Non-smoker. I have a glass of wine on weekends. That's it.",
        )
        self.assertEqual(answers["Interest area"], "Music, travel, and food. Anything to do with cooking, really.")
        self.assertEqual(answers["Do you want children/more children?"], "No, two is plenty")
        self.assertEqual(answers["Do you have pets?"], "Yes")
        self.assertEqual(
            answers["What type of relationship are you looking for?"],
            "A long-term partnership. I'm not looking to date around.",
        )

    def test_routes_supplied_interview_two_contextual_follow_ups(self):
        answers = map_answers(
            (
                TranscriptSegment(161.92, 166.0, "Let's move to the enjoyable part, which broad areas interest you."),
                TranscriptSegment(166.88, 170.08, "Art, food, and gardening. Those three in that order."),
                TranscriptSegment(171.28, 173.36, "Anything you'd add about those?"),
                TranscriptSegment(174.24, 178.56, "I run a small pottery class on Thursdays. It's the best part of my week."),
                TranscriptSegment(228.8, 231.28, "That goes in bold, favorite music."),
                TranscriptSegment(232.32, 237.12, "Classical and old Yugoslav folk. An unusual combination, I'm told."),
                TranscriptSegment(238.32, 239.36, "Anything to add?"),
                TranscriptSegment(240.32, 244.0, "I have a season ticket to the symphony. I'd happily bring someone."),
                TranscriptSegment(244.0, 247.28, "Noted and useful, do you read?"),
                TranscriptSegment(248.32, 251.52, "Constantly. Literary fiction, mostly translated."),
                TranscriptSegment(252.64, 253.68, "Anything to add?"),
                TranscriptSegment(254.64, 258.08, "I run a book club. Six women, 12 years, still going."),
                TranscriptSegment(475.6, 478.32, "Which activities would you want him to enjoy?"),
                TranscriptSegment(479.28, 483.2, "Cooking, concerts, gardening and long walks that have no purpose."),
                TranscriptSegment(484.4, 486.48, "Anything to add on activities?"),
                TranscriptSegment(487.36, 490.96, "He doesn't need to make pottery. He just shouldn't roll his eyes at it."),
                TranscriptSegment(490.96, 495.44, "Fair, which relationship backgrounds are acceptable?"),
                TranscriptSegment(496.4, 501.68, "Divorced, widowed or never married. All fine, not separated."),
            )
        )

        self.assertEqual(answers["Interest area - Comments"], "I run a small pottery class on Thursdays. It's the best part of my week.")
        self.assertEqual(answers["Favorite type of music - Comments"], "I have a season ticket to the symphony. I'd happily bring someone.")
        self.assertEqual(answers["Preferred reading material - Comments"], "I run a book club. Six women, 12 years, still going.")
        self.assertEqual(answers["Preferred activities - Comments"], "He doesn't need to make pottery. He just shouldn't roll his eyes at it.")
        self.assertEqual(answers["Preferred relationship status"], "Divorced, widowed or never married. All fine, not separated.")

    def test_separates_supplied_hsv_history_from_referral_and_partner_preferences(self):
        answers = map_answers(
            (
                TranscriptSegment(397.12, 400.08, "How did you hear about Camelot introductions?"),
                TranscriptSegment(401.04, 403.92, "A woman in my book club. She's been a member two years."),
                TranscriptSegment(
                    405.2,
                    411.52,
                    "One sensitive question before we move on and please take your time. Do you have HSV,",
                ),
                TranscriptSegment(411.52, 413.92, "meaning a partner would need to be accepting of it?"),
                TranscriptSegment(414.8, 415.52, "No, I don't."),
                TranscriptSegment(
                    416.8,
                    421.68,
                    "Thank you. Now the second half, which is about who you're hoping to meet. Which gender?",
                ),
                TranscriptSegment(422.72, 425.44, "Male. What age range?"),
            )
        )

        self.assertEqual(
            answers["How did you hear about Camelot Introductions?"],
            "A woman in my book club. She's been a member two years.",
        )
        self.assertEqual(answers["Does partner have to be accepting of HSV?"], "No")
        self.assertEqual(answers["Preferred gender in partner"], "Male")

    def test_maps_supplied_interview_one_known_differentiators(self):
        answers = map_answers(
            (
                TranscriptSegment(14.1, 15.94, "Can you give me your full name?"),
                TranscriptSegment(15.94, 18.14, "Daniel Robert Fernandez."),
                TranscriptSegment(
                    18.14,
                    23.22,
                    "No middle name on my documents, but Robert is what my family calls me.",
                ),
                TranscriptSegment(
                    23.22,
                    26.86,
                    "I'll put Robert in the middle name field. And how old are you?",
                ),
                TranscriptSegment(26.86, 28.36, "42."),
                TranscriptSegment(28.36, 30.2, "Which city do you live in?"),
                TranscriptSegment(30.2, 32.48, "Calgary, Alberta, Canada."),
                TranscriptSegment(88.78, 89.84, "Gender."),
                TranscriptSegment(89.84, 91.02, "Male."),
                TranscriptSegment(210.18, 211.74, "Do you have children?"),
                TranscriptSegment(211.74, 212.26, "Two."),
                TranscriptSegment(
                    245.68,
                    249.6,
                    "What's your highest completed education? Bachelor of Science.",
                ),
                TranscriptSegment(
                    249.6,
                    253.04,
                    "Computer science major, mathematics minor.",
                ),
                TranscriptSegment(253.04, 254.48, "And your work?"),
                TranscriptSegment(254.48, 256.24, "I'm a software engineer."),
                TranscriptSegment(289.66, 292.62, "Let's talk about who you're looking for, which gender."),
                TranscriptSegment(292.62, 293.98, "Female."),
                TranscriptSegment(375.66, 377.94, "Some of our members have HSV."),
                TranscriptSegment(377.94, 380.42, "Would you be open to a partner who does?"),
                TranscriptSegment(
                    380.42,
                    385.68,
                    "I'd want to talk to a doctor about it first, so maybe, not a straight no.",
                ),
            )
        )

        self.assertEqual(answers["First Name"], "Daniel")
        self.assertEqual(answers["Age"], 42)
        self.assertEqual(answers["Location City"], "Calgary")
        self.assertEqual(answers["Gender"], "Male")
        self.assertEqual(answers["Do you have children?"], "Yes")
        self.assertEqual(answers["Number of children"], 2)
        self.assertEqual(answers["Degree"], "Bachelor of Science")
        self.assertEqual(answers["Occupation/job type"], "Software engineer")
        self.assertEqual(answers["Preferred gender in partner"], "Female")
        self.assertEqual(
            answers["MAY be accepting of partner with HSV"],
            "Maybe - wants medical advice first",
        )
        self.assertNotIn("Number of grandchildren and ages", answers)
        self.assertNotIn("Dress size", answers)

    def test_maps_supplied_interview_two_known_differentiators(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    11.6,
                    14.8,
                    "Let's start with your full name, including any middle name.",
                ),
                TranscriptSegment(
                    15.68,
                    22.88,
                    "Alina marriage a Kovac. Marriage a with a J. Spelled the Croatian way. Got it. And your age.",
                ),
                TranscriptSegment(23.92, 26.48, "Fifty-one. I'm not going to pretend otherwise."),
                TranscriptSegment(42.8, 47.68, "I'll add a note, postal code. R3M, zero of four."),
                TranscriptSegment(
                    48.96,
                    54.08,
                    "And that's Winnipeg, Manitoba. Winnipeg, 23 years now.",
                ),
                TranscriptSegment(
                    98.72,
                    104.88,
                    "I can imagine now some profile details, gender. Female. "
                    "How would you describe your ethnic and cultural background?",
                ),
                TranscriptSegment(122.64, 127.12, "68 kilos. And your dress size for our records?"),
                TranscriptSegment(128.16, 131.76, "Twelve. How would you describe your build?"),
                TranscriptSegment(282.48, 284.48, "So, marital status widowed."),
                TranscriptSegment(285.36, 287.36, "Widowed since 2018."),
                TranscriptSegment(293.36, 294.48, "Do you have children?"),
                TranscriptSegment(295.52, 299.76, "One son, Luca, 27. He's an electrician in Brandon."),
                TranscriptSegment(301.04, 302.16, "Any grandchildren?"),
                TranscriptSegment(303.12, 306.0, "Two. A boy of four and a girl who is nearly two."),
                TranscriptSegment(347.2, 348.4, "What did you come out with?"),
                TranscriptSegment(
                    349.36,
                    353.44,
                    "A master of fine arts. Ceramics major, art history minor.",
                ),
                TranscriptSegment(354.56, 355.68, "And your work now?"),
                TranscriptSegment(
                    356.64,
                    363.04,
                    "I teach ceramics at the community college and I sell my own pieces. "
                    "The college is Red River.",
                ),
                TranscriptSegment(
                    416.8,
                    421.68,
                    "Thank you. Now the second half, which is about who you're hoping to meet. Which gender?",
                ),
                TranscriptSegment(422.72, 425.44, "Male. What age range?"),
                TranscriptSegment(544.08, 550.16, "That's a very useful filter. Would you be open to a partner who has HSV?"),
                TranscriptSegment(
                    551.28,
                    556.48,
                    "Yes, at my age, people come with histories. That's one of the less complicated ones.",
                ),
            )
        )

        self.assertEqual(answers["First Name"], "Alina")
        self.assertEqual(answers["Age"], 51)
        self.assertEqual(answers["Location City"], "Winnipeg")
        self.assertEqual(answers["Gender"], "Female")
        self.assertEqual(answers["Dress size"], 12)
        self.assertEqual(answers["Marital status"], "Widowed")
        self.assertEqual(
            answers["Number of grandchildren and ages"],
            "Two: boy age 4; girl nearly 2",
        )
        self.assertEqual(answers["Degree"], "Master of Fine Arts")
        self.assertEqual(answers["Occupation/job type"], "Ceramics instructor and artist")
        self.assertEqual(answers["Preferred gender in partner"], "Male")
        self.assertEqual(answers["Are you accepting of a partner with HSV?"], "Yes")
        self.assertNotIn("Email", answers)
        self.assertNotIn("Custody arrangements", answers)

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
