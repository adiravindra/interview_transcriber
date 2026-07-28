"""Pair standardized interviewer prompts with their literal candidate answers."""

import re

from models import QuestionRule, TranscriptSegment
from speaker_assignment import find_question_occurrences


def _prompt(phrase: str) -> str:
    """Match a complete spoken prompt with flexible internal whitespace."""
    escaped = re.escape(phrase).replace(r"\ ", r"\s+")
    return rf"(?<!\w){escaped}(?!\w)[.?!]*"


# These are deliberately explicit: an answer is emitted only after one of these
# recorded prompt aliases occurs.  The first alias is the workbook-facing prompt.
_PROMPTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("__full_name__", ("let's start with your full name, including any middle name", "what is your full name")),
    ("Age", ("how old are you", "what age are you")),
    ("__address__", ("what is your address", "home address")),
    ("Location City", ("what city do you live in", "location city")),
    ("Email", ("what is your email", "email address")),
    ("Res. Phone", ("residential phone", "home phone")),
    ("Cell phone", ("cell phone", "mobile phone")),
    ("Bus. phone (do NOT call)", ("business phone", "work phone")),
    ("Call until", ("call until", "best time to call")),
    ("Live in", ("who do you live with", "live in")),
    ("Accommodation - You:", ("what is your accommodation", "accommodation")),
    ("Distance willing to travel", ("how far are you willing to travel", "distance willing to travel")),
    ("Would you relocate?", ("would you relocate",)),
    ("Which cities?", ("which cities",)),
    ("Gender", ("what is your gender", "gender")),
    ("Ethnicity", ("what is your ethnicity", "ethnicity")),
    ("Cultural/ethnic background", ("cultural or ethnic background", "cultural ethnic background")),
    ("Height", ("what is your height", "how tall are you")), ("Weight", ("what is your weight", "how much do you weigh")),
    ("Dress size", ("what is your dress size", "dress size")), ("Body type/build", ("body type or build", "body type build")),
    ("Hair colour", ("hair colour", "hair color")), ("Eye colour", ("eye colour", "eye color")),
    ("Member's most attractive physical traits", ("most attractive physical traits",)),
    ("Smoker - Drinker", ("do you smoke or drink", "smoker drinker")),
    ("Interest area", ("interest area",)), ("Interest area - Comments", ("interest area comments",)),
    ("Activities/hobbies I enjoy", ("activities or hobbies you enjoy", "activities hobbies i enjoy")),
    ("Other activities/hobbies", ("other activities or hobbies", "other activities hobbies")),
    ("Live sports", ("live sports",)), ("Enjoy travel?", ("do you enjoy traveling", "do you enjoy travelling")),
    ("Places", ("what places", "places you have travelled")),
    ("Favorite type of food/restaurant", ("favorite food or restaurant type", "favourite food or restaurant type")),
    ("Favorite food/restaurants - Comments", ("favorite food restaurants comments", "favourite food restaurants comments")),
    ("Favorite type of music", ("favorite type of music", "favourite type of music")),
    ("Favorite type of music - Comments", ("favorite type of music comments", "favourite type of music comments")),
    ("Preferred reading material", ("preferred reading material",)),
    ("Preferred reading material - Comments", ("preferred reading material comments",)),
    ("Most attractive personality traits?", ("most attractive personality traits",)),
    ("Is there anything else you would like to share about yourself?", ("is there anything else you would like to share about yourself",)),
    ("Marital status", ("what is your marital status",)), ("Since", ("since when",)), ("Length of marriage", ("length of marriage",)),
    ("Do you have children?", ("do you have children",)), ("Number of children", ("number of children",)),
    ("Names, ages and employment/education status of children", ("names ages and employment education status of children",)),
    ("Custody arrangements", ("custody arrangements",)), ("Number of grandchildren and ages", ("number of grandchildren and ages",)),
    ("Do you want children/more children?", ("do you want children or more children",)), ("Do you have pets?", ("do you have pets",)),
    ("Type of pet", ("type of pet",)), ("If ''Other'', please specify", ("if other please specify",)),
    ("Do you have any pet allergies?", ("do you have any pet allergies",)), ("Pet allergies - Additional information", ("pet allergies additional information",)),
    ("Highest education level completed", ("highest education level completed",)), ("High school grade", ("high school grade",)),
    ("Post secondary years", ("post secondary years",)),
    ("Degree", ("what degree did you earn", "what is your degree")),
    ("Major", ("what was your major", "what is your major")),
    ("Minor", ("what was your minor", "what is your minor")),
    ("Occupation/job type", ("occupation or job type", "occupation job type")), ("Tell me a few words about your occupation", ("tell me a few words about your occupation",)),
    ("Occupation - Company Name", ("occupation company name", "company name")), ("Income", ("income",)),
    ("Faith/Religion", ("faith or religion", "faith religion")), ("Denomination", ("denomination",)),
    ("Faith/religion - Additional information", ("faith religion additional information",)), ("Criminal record", ("criminal record",)),
    ("How did you hear about Camelot Introductions?", ("how did you hear about camelot introductions",)),
    ("Does partner have to be accepting of HSV?", ("does partner have to be accepting of hsv",)),
    ("Preferred gender in partner", ("preferred gender in partner",)), ("Preferred age in partner", ("preferred age in partner",)),
    ("Preferred age in partner (- years younger to + years older)", ("years younger to years older",)),
    ("Preferred height in partner", ("preferred height in partner",)),
    ("In a partner, the following body type/build is acceptable", ("following body type build is acceptable",)),
    ("Dating people of the same race", ("dating people of the same race",)), ("Preferred ethnicity in  partner", ("preferred ethnicity in partner",)),
    ("Preferred physical traits in partner", ("preferred physical traits in partner",)), ("Preferred personality traits in partner", ("preferred personality traits in partner",)),
    ("Activities I want to share with my partner", ("activities i want to share with my partner",)), ("Preferred activities - Comments", ("preferred activities comments",)),
    ("Preferred relationship status", ("preferred relationship status",)), ("Accept partner with children?", ("accept partner with children",)),
    ("Accept partner with children - Comments", ("accept partner with children comments",)), ("Accept partner with pets?", ("accept partner with pets",)),
    ("Accept partner with the following pets", ("accept partner with the following pets",)), ("Faith/religion/denomination preferences", ("faith religion denomination preferences",)),
    ("Following occupations are acceptable", ("following occupations are acceptable",)), ("Following occupation are acceptable - Comments", ("following occupation are acceptable comments",)),
    ("Are you accepting of a partner with HSV?", ("are you accepting of a partner with hsv",)), ("MAY be accepting of partner with HSV", ("may be accepting of partner with hsv",)),
    ("What type of relationship are you looking for?", ("what type of relationship are you looking for",)),
)

_FOLLOW_UP_KEY = "__contextual_follow_up__"
_FOLLOW_UP_PATTERNS = ("anything to add there", "anything you'd add about those", "anything to add")
_COMMENT_FIELDS = {
    "Interest area": "Interest area - Comments",
    "Favorite type of food/restaurant": "Favorite food/restaurants - Comments",
    "Favorite type of music": "Favorite type of music - Comments",
    "Preferred reading material": "Preferred reading material - Comments",
    "Activities I want to share with my partner": "Preferred activities - Comments",
    "Accept partner with children?": "Accept partner with children - Comments",
    "Faith/Religion": "Faith/religion - Additional information",
    "Do you have any pet allergies?": "Pet allergies - Additional information",
    "Following occupations are acceptable": "Following occupation are acceptable - Comments",
}

PROMPT_RULES = tuple(QuestionRule(key, tuple(_prompt(alias) for alias in aliases)) for key, aliases in _PROMPTS) + (
    QuestionRule(_FOLLOW_UP_KEY, tuple(_prompt(alias) for alias in _FOLLOW_UP_PATTERNS)),
)

_ACKNOWLEDGEMENT = re.compile(
    r"\s+(?:Noted|Good to know|That's useful|That goes in bold|I'll flag(?:\s+[^.?!]+)?)[.!?]*\s*$",
    re.IGNORECASE,
)


def _text_between(segments: tuple[TranscriptSegment, ...], current, following) -> str:
    parts = [segments[current.segment_index].text[current.end_offset :]]
    for index in range(current.segment_index + 1, following.segment_index):
        parts.append(segments[index].text)
    if following.segment_index == current.segment_index:
        parts[-1] = segments[current.segment_index].text[current.end_offset : following.start_offset]
    else:
        parts.append(segments[following.segment_index].text[: following.start_offset])
    return " ".join(part.strip() for part in parts if part.strip())


def _answer_text(text: str) -> str:
    return _ACKNOWLEDGEMENT.sub("", text).strip()


def pair_raw_answers(segments: tuple[TranscriptSegment, ...]) -> dict[str, str]:
    """Return only explicitly asked fields, preserving the answers actually said."""
    occurrences = find_question_occurrences(segments, PROMPT_RULES)
    answers: dict[str, str] = {}
    preceding_key: str | None = None
    for index, occurrence in enumerate(occurrences):
        key = occurrence.key
        if key == _FOLLOW_UP_KEY:
            key = _COMMENT_FIELDS.get(preceding_key or "", _FOLLOW_UP_KEY)
        following = occurrences[index + 1] if index + 1 < len(occurrences) else None
        if following is None:
            parts = [segments[occurrence.segment_index].text[occurrence.end_offset :]]
            parts.extend(segment.text for segment in segments[occurrence.segment_index + 1 :])
            raw_answer = " ".join(part.strip() for part in parts if part.strip())
        else:
            raw_answer = _text_between(segments, occurrence, following)
        answer = _answer_text(raw_answer)
        if key != _FOLLOW_UP_KEY and answer:
            answers[key] = answer
        if occurrence.key != _FOLLOW_UP_KEY:
            preceding_key = occurrence.key
    return answers
