import unittest

from models import TranscriptSegment
from qa_pairing import map_answers


class MapAnswersTests(unittest.TestCase):
    def test_hsv_intent_classifier_distinguishes_rejection_acceptance_and_uncertainty(self):
        cases = (
            ("No, I am not open to that.", "Are you accepting of a partner with HSV?", "No"),
            ("I would not be open to that.", "Are you accepting of a partner with HSV?", "No"),
            ("I cannot accept that.", "Are you accepting of a partner with HSV?", "No"),
            ("Yes, I am open to that.", "Are you accepting of a partner with HSV?", "Yes"),
            ("I am willing to consider it.", "Are you accepting of a partner with HSV?", "Yes"),
            ("I do not object.", "Are you accepting of a partner with HSV?", "Yes"),
            ("I don't mind.", "Are you accepting of a partner with HSV?", "Yes"),
            ("I do not know enough to decide.", "MAY be accepting of partner with HSV", "I do not know enough to decide"),
            ("I'm not sure.", "MAY be accepting of partner with HSV", "I'm not sure"),
            ("I need medical advice from a doctor first.", "MAY be accepting of partner with HSV", "Maybe - wants medical advice first"),
            ("It depends, maybe.", "MAY be accepting of partner with HSV", "It depends, maybe"),
        )
        for answer, header, expected in cases:
            with self.subTest(answer=answer):
                mapped = map_answers(
                    (TranscriptSegment(0, 2, f"Would you be open to a partner who has HSV? {answer}"),)
                )
                self.assertEqual(mapped.get(header), expected)
                other = (
                    "MAY be accepting of partner with HSV"
                    if header == "Are you accepting of a partner with HSV?"
                    else "Are you accepting of a partner with HSV?"
                )
                self.assertNotIn(other, mapped)

    def test_hsv_leading_explicit_intent_precedes_later_uncertainty(self):
        cases = (
            ("No, but I would ask a doctor and maybe revisit it.", "No"),
            ("I cannot accept that, even if a doctor says maybe.", "No"),
            ("Yes, though I might ask a doctor later.", "Yes"),
            ("I am open to it, but maybe I need advice.", "Yes"),
        )
        for answer, expected in cases:
            with self.subTest(answer=answer):
                mapped = map_answers((TranscriptSegment(0, 2, f"Would you be open to a partner who has HSV? {answer}"),))
                self.assertEqual(mapped.get("Are you accepting of a partner with HSV?"), expected)
                self.assertNotIn("MAY be accepting of partner with HSV", mapped)
        uncertain = map_answers((TranscriptSegment(0, 2, "Would you be open to a partner who has HSV? Maybe; I need a doctor first."),))
        self.assertEqual(uncertain.get("MAY be accepting of partner with HSV"), "Maybe - wants medical advice first")

    def test_hsv_leading_open_and_willing_rejections_precede_later_uncertainty(self):
        answers = (
            "I am not open to that, even if maybe later.",
            "I'm not open to that, though I might ask a doctor later.",
            "I would not be open to that, even if a doctor says maybe.",
            "I wouldn't be open to that, though maybe I could revisit it later.",
            "I am not willing to consider it, even with medical advice.",
            "I'm not willing to consider it, though maybe later.",
            "I would not be willing to consider it, even if a doctor suggested it.",
            "I wouldn't be willing to consider it, though maybe I could revisit it.",
        )
        for answer in answers:
            with self.subTest(answer=answer):
                mapped = map_answers(
                    (TranscriptSegment(0, 2, f"Would you be open to a partner who has HSV? {answer}"),)
                )
                self.assertEqual(
                    mapped.get("Are you accepting of a partner with HSV?"),
                    "No",
                )
                self.assertNotIn("MAY be accepting of partner with HSV", mapped)

    def test_pet_explicit_negatives_precede_i_do_affirmative(self):
        negatives = (
            "I do not have any pets.",
            "I don't have pets.",
            "No pets.",
            "I used to have a dog, but I do not anymore.",
        )
        for answer in negatives:
            with self.subTest(answer=answer):
                mapped = map_answers(
                    (TranscriptSegment(0, 2, f"Do you have pets? {answer}"),)
                )
                self.assertEqual(mapped.get("Do you have pets?"), "No")

    def test_spoken_number_parser_accepts_only_complete_zero_to_one_hundred_answers(self):
        positives = (
            ("How old are you? Zero.", "Age", 0),
            ("How old are you? Nineteen.", "Age", 19),
            ("How old are you? Twenty-seven.", "Age", 27),
            ("How old are you? Eighty four years old.", "Age", 84),
            ("How old are you? I am one hundred years old.", "Age", 100),
            ("And your dress size for our records? Thirty-two.", "Dress size", 32),
        )
        for excerpt, header, expected in positives:
            with self.subTest(excerpt=excerpt):
                self.assertEqual(
                    map_answers((TranscriptSegment(0, 2, excerpt),)).get(header),
                    expected,
                )
        negatives = (
            "How old are you? I have fifty reasons not to answer.",
            "How old are you? Twenty-seven and feeling younger every day.",
            "And your dress size for our records? Around twelve, depending on the brand.",
            "How old are you? One hundred and one.",
            "How old are you? 42.5.",
            "And your dress size for our records? 12.5.",
            "How old are you? 42. I feel younger.",
        )
        for excerpt in negatives:
            with self.subTest(excerpt=excerpt):
                self.assertNotIn(
                    "Dress size" if "dress size" in excerpt.lower() else "Age",
                    map_answers((TranscriptSegment(0, 2, excerpt),)),
                )

    def test_supplied_real_prompt_alias_and_normalizer_matrix(self):
        cases = (
            ("email", "What's the best email to reach you on? Daniel.fernandis at example.com. And a cell number? 587-555-0134.", "Email", "Daniel.fernandis at example.com."),
            ("cell", "And a cell number? 587-555-0134. Do you have a work number? I do, but please don't call it.", "Cell phone", "(587) 555-0134"),
            ("call time", "How late in the evening can we call you? 9 p.m. is fine. After that, I'm usually asleep. Do you live alone or with others? Alone.", "Call until", "9 p.m. is fine. After that, I'm usually asleep."),
            ("living arrangement", "Do you live alone or with others? Alone. My daughter stays with me every second weekend. Do you own or rent? I own.", "Live in", "Alone. My daughter stays with me every second weekend."),
            ("accommodation", "Do you own or rent? I own small townhouse near Fish Creek Park. How far would you travel to meet someone? About 50 kilometers.", "Accommodation - You:", "I own small townhouse near Fish Creek Park"),
            ("distance", "How far would you travel to meet someone? About 50 kilometers. So Calgary and just outside it. Would you relocate for the right person? Maybe.", "Number of km?", 50),
            ("distance raw direct", "How far would you travel to meet someone? About 50 kilometers. So Calgary and just outside it. Would you relocate for the right person? Maybe, Edmonton or Vancouver.", "Distance willing to travel", "About 50 kilometers. So Calgary and just outside it."),
            ("relocation", "Would you relocate for the right person? Maybe, Edmonton or Vancouver. Nothing further than that because of my daughter. That's a fair boundary. Now some details for your profile. Gender. Male.", "Would you relocate?", "Maybe, Edmonton or Vancouver. Nothing further than that because of my daughter."),
            ("cultural background", "How would you describe your ethnic and cultural background? South Asian. My parents came from Goa in India. How tall are you? Five foot nine.", "Cultural/ethnic background", "South Asian. My parents came from Goa in India."),
            ("weight", "Roughly, what do you weigh? 78 kilos. How would you describe your build? Average.", "Weight", "78 kilos"),
            ("build", "How would you describe your build? Average, I'd like to say athletic, but I'd be lying. Hair color. Black.", "Body type/build", "Average, I'd like to say athletic, but I'd be lying"),
            ("physical trait", "What do people usually notice first about you? My laugh, I think. People say it's loud. Do you smoke or drink? Non-smoker.", "Member's most attractive physical traits", "My laugh, I think. People say it's loud."),
            ("hair colour direct", "Honesty is good, hair color. Black with some gray coming in at the sides. Eye color. Brown.", "Hair colour", "Black with some gray coming in at the sides"),
            ("eye colour direct", "Eye color. Brown. What do people usually notice first about you? My laugh, I think.", "Eye colour", "Brown"),
            ("interest", "Which areas interest you? Music, travel, and food. Anything to do with cooking, really. What hobbies do you actually do? I hike.", "Interest area", "Music, travel, and food. Anything to do with cooking, really."),
            ("hobbies", "What hobbies do you actually do? I hike, I cook a lot, and I play guitar badly. Do you follow live sports? Hockey.", "Activities/hobbies I enjoy", "I hike, I cook a lot, and I play guitar badly."),
            ("sports", "Do you follow live sports? Hockey, flame season tickets, though I share them with my brother. Do you enjoy traveling? Very much.", "Live sports", "Hockey, flame season tickets, though I share them with my brother"),
            ("travel direct", "Do you enjoy traveling? Very much. I've been to Japan and Italy. Portugal is next on my list. Favorite food or restaurant type? Thai and Italian.", "Enjoy travel?", "Very much. I've been to Japan and Italy. Portugal is next on my list."),
            ("food", "Favorite food or restaurant type? Thai and Italian. I'm vegetarian, so I look for places that take that seriously. Favorite music? Jazz.", "Favorite type of food/restaurant", "Thai and Italian. I'm vegetarian, so I look for places that take that seriously."),
            ("music", "Favorite music? Jazz and old rock. I go to live shows whenever I can. Do you read? Biographies mostly.", "Favorite type of music", "Jazz and old rock. I go to live shows whenever I can."),
            ("reading", "Do you read? Biographies mostly. About a book a month. What would you say are your best personality traits? Patient.", "Preferred reading material", "Biographies mostly. About a book a month."),
            ("self traits", "What would you say are your best personality traits? Patient, loyal. Anything else you'd want to match to know about you? I volunteer.", "Most attractive personality traits?", "Patient, loyal."),
            ("self share direct", "Anything else you'd want to match to know about you? I volunteer at a food bank two Saturdays a month. It matters to me. That's lovely, and it goes in your profile. Now, some personal history. What's your marital status? Divorced since March 2019.", "Is there anything else you would like to share about yourself?", "I volunteer at a food bank two Saturdays a month. It matters to me."),
            ("marital", "What's your marital status? Divorced since March 2019. How long was the marriage? 11 years.", "Marital status", "Divorced"),
            ("marriage length", "How long was the marriage? 11 years. Do you have children? Two.", "Length of marriage", "11 years"),
            ("children", "Do you have children? Two. Meyer is 14 in grade 9. What's the custody arrangement? Shared.", "Number of children", 2),
            ("child details direct", "Do you have children? Two. Meyer is 14 in grade 9. Ariane is 19 at the University of Calgary. What's the custody arrangement? Shared, Meyer is with me alternate weekends.", "Names, ages and employment/education status of children", "Meyer is 14 in grade 9. Ariane is 19 at the University of Calgary."),
            ("custody", "What's the custody arrangement? Shared, Meyer is with me alternate weekends and half the holidays. Do you want more children? No.", "Custody arrangements", "Shared, Meyer is with me alternate weekends and half the holidays."),
            ("pets", "Any pets? A rescue dog, Bruno. Any pet allergies? Cats, mildly.", "Type of pet", "Dog"),
            ("other pet type direct", "Do you have pets? I do. Not a usual one. Go on. A tortoise. His name is Tito and he is 40 years old. I'll put that under other and specify any animal allergies. None at all.", "Type of pet", "Other"),
            ("other pet detail direct", "Do you have pets? I do. Not a usual one. Go on. A tortoise. His name is Tito and he is 40 years old. I'll put that under other and specify any animal allergies. None at all.", "If ''Other'', please specify", "Tortoise"),
            ("allergies", "Any pet allergies? Cats, mildly. I can be around them. What's your highest completed education? Bachelor of Science.", "Do you have any pet allergies?", "Cats, mildly. I can be around them."),
            ("education", "What's your highest completed education? Bachelor of Science. Computer science major, mathematics minor. And your work? I'm a software engineer.", "Degree", "Bachelor of Science"),
            ("computer science major direct", "What's your highest completed education? Bachelor of Science. Computer science major, mathematics minor. And your work? I'm a software engineer.", "Major", "Computer science"),
            ("education sequence direct", "What's your highest completed education? Bachelor of Science. Computer science major, mathematics minor. And your work? I'm a software engineer. I build web systems for banks. I work at Nova Systems. May I ask about income range? This stays private. Between 80 and 100,000.", "Highest education level completed", "Bachelor of Science. Computer science major, mathematics minor."),
            ("occupation", "And your work? I'm a software engineer. I build web systems for banks. May I ask about income range? This stays private. Between 80 and 100,000.", "Occupation/job type", "Software engineer"),
            ("nova occupation sequence direct", "And your work? I'm a software engineer. I build web systems for banks. I work at Nova Systems. May I ask about income range? This stays private. Between 80 and 100,000.", "Occupation/job type", "Software engineer"),
            ("income", "May I ask about income range? This stays private. Between 80 and 100,000. Do you follow a face? Catholic.", "Income", "Between 80 and 100,000"),
            ("faith", "Do you follow a face? Catholic, I go to Mass most Sundays, but I'm not strict about it. Any criminal record? One speeding ticket.", "Faith/Religion", "Catholic, I go to Mass most Sundays, but I'm not strict about it"),
            ("criminal", "Any criminal record? One speeding ticket in 2011, nothing else. And how did you hear about Camelot introductions? A friend.", "Criminal record", "One speeding ticket in 2011, nothing else"),
            ("referral", "And how did you hear about Camelot introductions? A friend from my hiking group. She met her husband through you. Which gender? Female.", "How did you hear about Camelot Introductions?", "A friend from my hiking group. She met her husband through you."),
            ("partner gender", "Let's talk about who you're looking for, which gender. Female. What age range? 35 to 48.", "Preferred gender in partner", "Female"),
            ("partner age", "What age range? 35 to 48, say five years younger to six years older. Any height preference? Not really.", "Preferred age in partner", "35 to 48, say five years younger to six years older"),
            ("partner height", "Any height preference? Not really. Anything from five foot two to five foot nine. What builds are acceptable to you? Slim.", "Preferred height in partner", "Not really. Anything from five foot two to five foot nine."),
            ("partner build", "What builds are acceptable to you? Slim, average, athletic, curvy. Do you prefer to date within your own ethnicity? No preference.", "In a partner, the following body type/build is acceptable", "Slim, average, athletic, curvy"),
            ("same race", "Do you prefer to date within your own ethnicity? No preference. What personality traits matter most? Kind.", "Dating people of the same race", "No preference"),
            ("partner traits", "What personality traits matter most? Kind, honest, and independent. What would you want to do together? Cook.", "Preferred personality traits in partner", "Kind, honest, and independent."),
            ("shared activities", "What would you want to do together? Cook, travel, get outdoors. Which relationship backgrounds are acceptable? Single.", "Activities I want to share with my partner", "Cook, travel, get outdoors."),
            ("relationship background", "Which relationship backgrounds are acceptable? Single, divorced, or widowed, all fine. Would you accept a partner who has children? Yes.", "Preferred relationship status", "Single, divorced, or widowed, all fine"),
            ("partner children", "Would you accept a partner who has children? Yes, preferably older than 10. Would you accept a partner with pets? Dogs, yes.", "Accept partner with children?", "Yes, preferably older than 10"),
            ("partner pets", "Would you accept a partner with pets? Dogs, yes. Fish, yes. Any preference on her faith? Catholic would be easy.", "Accept partner with pets?", "Dogs, yes. Fish, yes."),
            ("partner faith", "Any preference on her faith? Catholic would be easy, but it's not a requirement. Any occupations, you'd rule out? None.", "Faith/religion/denomination preferences", "Catholic would be easy, but it's not a requirement."),
            ("occupation exclusions", "Any occupations, you'd rule out? None. I would just prefer someone with fairly steady hours. Some of our members have HSV. Would you be open to a partner who does? Maybe.", "Following occupations are acceptable", "None. I would just prefer someone with fairly steady hours."),
            ("relationship goal", "And finally, what are you actually looking for here? A long-term partnership. I'm not looking to date around.", "What type of relationship are you looking for?", "A long-term partnership. I'm not looking to date around."),
            ("home phone", "Do you have a home landline? I do 204-555-0172, but nobody uses it except my mother. And a mobile? 204-555-0488.", "Res. Phone", "(204) 555-0172"),
            ("dress", "And your dress size for our records? Twelve. How would you describe your build? Curvy.", "Dress size", 12),
            ("other hobby", "Anything not on our standard list? Beekeeping. I have two hives at the back of the garden. Do you follow live sports? Not really.", "Other activities/hobbies", "Beekeeping. I have two hives at the back of the garden."),
            ("food comment direct", "Favorite food or restaurant type? Mediterranean. Anything grilled, anything with lemon. Anything to add there? I have a shellfish allergy. It's mild, but restaurants should know. That goes in bold, favorite music. Classical and old Yugoslav folk.", "Favorite food/restaurants - Comments", "I have a shellfish allergy. It's mild, but restaurants should know."),
            ("grandchildren", "Any grandchildren? Two. A boy of four and a girl who is nearly two. Do you want more children of your own? Absolutely not.", "Number of grandchildren and ages", "Two: boy age 4; girl nearly 2"),
            ("school grade", "Now, education. Which grade did you finish in secondary school? The Croatian equivalent of grade 12. And how many years of study after that? Five.", "High school grade", "The Croatian equivalent of grade 12"),
            ("post secondary", "And how many years of study after that? Five. It was a combined program. What did you come out with? A master of fine arts.", "Post secondary years", "Five. It was a combined program."),
            ("degree major minor", "What did you come out with? A master of fine arts. Ceramics major, art history minor. And your work now? I teach ceramics.", "Minor", "Art history"),
            ("ceramics major direct", "What did you come out with? A master of fine arts. Ceramics major, art history minor. And your work now? I teach ceramics.", "Major", "Ceramics"),
            ("denomination direct", "Any denomination. Note to add. Roman Catholic. I go at Christmas and Easter and I light candles when I worry. That's honest and it's how most people actually are. Any criminal record? None.", "Denomination", "Roman Catholic. I go at Christmas and Easter and I light candles when I worry."),
            ("artist occupation", "And your work now? I teach ceramics at the community college and I sell my own pieces. May I ask your income range? It stays private to us. Between 50 and 65,000.", "Occupation/job type", "Ceramics instructor and artist"),
            ("physical preference", "Any physical traits you're drawn to? Good posture. Kind eyes. What personality traits matter most? Curious.", "Preferred physical traits in partner", "Good posture. Kind eyes."),
            ("activity comment", "Which activities would you want him to enjoy? Cooking, concerts. Anything to add on activities? He doesn't need to make pottery. Fair, which relationship backgrounds are acceptable? Divorced.", "Preferred activities - Comments", "He doesn't need to make pottery."),
            ("occupation comment direct", "Any occupations you'd rule out? None at all. Anything to add there? I'd prefer someone who is either retired or close to it. I want a person with time. That's a very useful filter. Would you be open to a partner who has HSV? Yes, at my age, people come with histories.", "Following occupation are acceptable - Comments", "I'd prefer someone who is either retired or close to it. I want a person with time."),
            ("hsv yes", "Would you be open to a partner who has HSV? Yes, at my age, people come with histories. How far would you travel to meet someone? 80 kilometers.", "Are you accepting of a partner with HSV?", "Yes"),
        )
        for name, excerpt, header, expected in cases:
            with self.subTest(name=name, header=header):
                self.assertEqual(
                    map_answers((TranscriptSegment(0, 10, excerpt),)).get(header),
                    expected,
                )

    def test_hsv_explicit_no_takes_precedence_over_later_yes_words(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    4,
                    "Would you be open to a partner who has HSV? "
                    "No. I said yes to testing, but no to this.",
                ),
            )
        )
        self.assertEqual(answers["Are you accepting of a partner with HSV?"], "No")
        self.assertNotIn("MAY be accepting of partner with HSV", answers)

    def test_hsv_explicit_yes_and_maybe_remain_distinct(self):
        yes = map_answers(
            (TranscriptSegment(0, 2, "Would you be open to a partner who has HSV? Yes."),)
        )
        maybe = map_answers(
            (
                TranscriptSegment(
                    0,
                    3,
                    "Some of our members have HSV. Would you be open to a partner who does? Maybe.",
                ),
            )
        )
        self.assertEqual(yes["Are you accepting of a partner with HSV?"], "Yes")
        self.assertNotIn("MAY be accepting of partner with HSV", yes)
        self.assertEqual(maybe["MAY be accepting of partner with HSV"], "Maybe")
        self.assertNotIn("Are you accepting of a partner with HSV?", maybe)

    def test_pet_ownership_requires_explicit_current_ownership(self):
        used_to = map_answers(
            (TranscriptSegment(0, 2, "Do you have pets? I used to, but I do not anymore."),)
        )
        refused = map_answers(
            (TranscriptSegment(0, 2, "Do you have pets? I'd rather not answer."),)
        )
        current = map_answers(
            (TranscriptSegment(0, 2, "Do you have pets? A rescue dog, Bruno."),)
        )
        self.assertEqual(used_to["Do you have pets?"], "No")
        self.assertNotIn("Do you have pets?", refused)
        self.assertEqual(current["Do you have pets?"], "Yes")
        self.assertEqual(current["Type of pet"], "Dog")

    def test_candidate_acknowledgement_words_are_preserved(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    4,
                    "Most attractive personality traits? "
                    "I want to feel understood. I noted every detail.",
                ),
            )
        )
        self.assertEqual(
            answers["Most attractive personality traits?"],
            "I want to feel understood. I noted every detail.",
        )

    def test_whole_trailing_interviewer_acknowledgement_is_removed(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    4,
                    "Most attractive personality traits? Patient and loyal. Understood.",
                ),
            )
        )
        self.assertEqual(answers["Most attractive personality traits?"], "Patient and loyal.")

    def test_bare_prompt_aliases_do_not_match_longer_candidate_statements(self):
        answers = map_answers(
            (
                TranscriptSegment(
                    0,
                    6,
                    "Most attractive personality traits? "
                    "Do you read my expression as guarded? And your age group matters. "
                    "Which gender roles work is a separate issue. And your work ethic matters.",
                ),
            )
        )
        self.assertEqual(
            answers["Most attractive personality traits?"],
            "Do you read my expression as guarded? And your age group matters. "
            "Which gender roles work is a separate issue. And your work ethic matters.",
        )
        self.assertNotIn("Preferred reading material", answers)
        self.assertNotIn("Age", answers)
        self.assertNotIn("Preferred gender in partner", answers)
        self.assertNotIn("Occupation/job type", answers)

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
