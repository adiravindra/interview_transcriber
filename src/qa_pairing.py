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
    ("__full_name__", ("let's start with your full name, including any middle name", "what is your full name", "can you give me your full name")),
    ("Age", ("how old are you", "what age are you")),
    ("__address__", ("what is your address", "home address")),
    ("Location Street Address", ("what's your street address", "what is your street address")),
    ("Location Suite/Apt #", ("is there a unit or apartment number", "unit or apartment number")),
    ("Location Postal/Zip code", ("postal code", "zip code")),
    ("Location City", ("what city do you live in", "which city do you live in", "location city")),
    ("Email", ("what is your email", "email address")),
    ("Res. Phone", ("residential phone", "home phone")),
    ("Cell phone", ("cell phone", "mobile phone")),
    ("Bus. phone (do NOT call)", ("business phone", "work phone", "work number")),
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
    ("__hsv_acceptance__", ("would you be open to a partner who does",)),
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
# Keep every workbook-facing prompt in exactly one category. New prompt keys are
# scalar by default; prose-bearing fields must be explicitly designated narrative.
_NARRATIVE_HEADERS = {
    "Cultural/ethnic background",
    "Member's most attractive physical traits",
    "Interest area - Comments",
    "Activities/hobbies I enjoy",
    "Other activities/hobbies",
    "Places",
    "Favorite food/restaurants - Comments",
    "Favorite type of music - Comments",
    "Preferred reading material - Comments",
    "Most attractive personality traits?",
    "Is there anything else you would like to share about yourself?",
    "Names, ages and employment/education status of children",
    "Custody arrangements",
    "Pet allergies - Additional information",
    "Tell me a few words about your occupation",
    "Faith/religion - Additional information",
    "Preferred physical traits in partner",
    "Preferred personality traits in partner",
    "Activities I want to share with my partner",
    "Preferred activities - Comments",
    "Accept partner with children - Comments",
    "Faith/religion/denomination preferences",
    "Following occupation are acceptable - Comments",
    "What type of relationship are you looking for?",
}
_SCALAR_HEADERS = frozenset(
    key for key, _aliases in _PROMPTS
    if not key.startswith("__") and key not in _NARRATIVE_HEADERS
)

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


def _trim_scalar(value: str) -> str:
    """Remove terminal punctuation only from short, single-cell values."""
    value = value.strip()
    if len(value) <= 80 and value.count(".") <= 1 and value.count("!") == 0 and value.count("?") == 0:
        return value.rstrip(". ")
    return value


def split_full_name(value: str) -> dict[str, str]:
    """Map two or three clear name tokens; otherwise keep the whole value as First Name."""
    tokens = _trim_scalar(value).split()
    if len(tokens) == 2 and all(token.replace("-", "").isalpha() for token in tokens):
        return {"First Name": tokens[0], "Last Name": tokens[1]}
    if len(tokens) == 3 and all(token.replace("-", "").isalpha() for token in tokens):
        return {"First Name": tokens[0], "Middle Name": tokens[1], "Last Name": tokens[2]}
    return {"First Name": _trim_scalar(value)}


def split_location(value: str) -> dict[str, str]:
    """Split exactly three comma-separated city/region/country parts."""
    parts = [_trim_scalar(part) for part in value.split(",")]
    if len(parts) != 3 or not all(parts):
        return {}
    return {
        "Location City": parts[0],
        "Location State/County/Province": parts[1],
        "Location Country": parts[2],
    }


def normalize_phone(value: str) -> str | None:
    """Format only an unambiguous ten-digit North American phone number."""
    digits = "".join(re.findall(r"\d", value))
    has_extension = bool(re.search(r"\b(?:ext(?:ension)?|x)\.?\s*\d+\b", value, re.I))
    if len(digits) != 10 or has_extension:
        return None
    return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"


def _numbered_unit(value: str) -> str:
    """Normalize only an explicitly spoken unit number word."""
    words = {
        "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
        "six": "6", "seven": "7", "eight": "8", "nine": "9", "ten": "10",
    }
    match = re.fullmatch(r"\s*(unit|apt(?:artment)?|suite)\s+([\w-]+)\s*[.]?\s*", value, re.I)
    if not match:
        return _trim_scalar(value)
    number = words.get(match.group(2).lower(), match.group(2))
    return f"Unit {number}"


def _education_parts(value: str) -> dict[str, str]:
    result: dict[str, str] = {}
    degree = re.search(r"\b([A-Za-z.' ]+(?:degree|diploma|certificate))\b", value, re.I)
    major = re.search(r"\b(?:major(?:ed)?\s+in|degree\s+in)\s+([^,.;]+)", value, re.I)
    minor = re.search(r"\bminor(?:ed)?\s+in\s+([^,.;]+)", value, re.I)
    if degree:
        result["Degree"] = _trim_scalar(degree.group(1))
    if major:
        result["Major"] = _trim_scalar(major.group(1))
    if minor:
        result["Minor"] = _trim_scalar(minor.group(1))
    return result


def _hsv_answer(value: str) -> dict[str, str]:
    lowered = value.lower()
    if re.search(r"\byes\b", lowered) and not re.search(r"\b(maybe|if|but)\b", lowered):
        return {"Are you accepting of a partner with HSV?": "Yes"}
    if re.search(r"\b(maybe|if|depends|doctor)\b", lowered):
        if "doctor" in lowered:
            return {"MAY be accepting of partner with HSV": "Maybe - wants medical advice first"}
        return {"MAY be accepting of partner with HSV": _trim_scalar(value)}
    return {}


def _preferred_age_description(value: str) -> str | None:
    """Return an explicitly spoken younger/older clause, without calculating one."""
    match = re.search(r"(?:up to\s+)?([^,.]+?years?\s+younger\s+(?:or|to)\s+[^,.]+?years?\s+older)", value, re.I)
    return _trim_scalar(match.group(1)) if match else None


def _has_hsv_context_for_follow_up(segments: tuple[TranscriptSegment, ...]) -> bool:
    """Return whether the last HSV follow-up has directly preceding HSV context."""
    occurrences = find_question_occurrences(segments, PROMPT_RULES)
    hsv_prompts = {
        "Does partner have to be accepting of HSV?",
        "Are you accepting of a partner with HSV?",
        "MAY be accepting of partner with HSV",
    }
    eligible = False
    for index, occurrence in enumerate(occurrences):
        if occurrence.key == "__hsv_acceptance__":
            eligible = index > 0 and occurrences[index - 1].key in hsv_prompts
    return eligible


def map_answers(segments: tuple[TranscriptSegment, ...]) -> dict[str, str | int]:
    """Return conservative values keyed by validated workbook headers."""
    raw_answers = pair_raw_answers(segments)
    mapped: dict[str, str | int] = {}
    phone_fields = {"Res. Phone", "Cell phone", "Bus. phone (do NOT call)"}
    hsv_follow_up_has_context = _has_hsv_context_for_follow_up(segments)

    for key, value in raw_answers.items():
        if key == "__full_name__":
            mapped.update(split_full_name(value))
        elif key == "Location City":
            mapped.update(split_location(value) or {key: _trim_scalar(value)})
        elif key == "Location Suite/Apt #":
            mapped[key] = _numbered_unit(value)
        elif key in phone_fields:
            phone = normalize_phone(value)
            if phone:
                mapped[key] = phone
            elif len(re.findall(r"\d", value)) >= 10:
                mapped[key] = value
        elif key == "Age":
            match = re.fullmatch(
                r"\s*(?:i(?:['’]m|\s+am)\s+)?(\d{1,3})(?:\s+years?\s+old)?\s*[.]?\s*",
                value,
                re.I,
            )
            if match:
                mapped[key] = int(match.group(1))
        elif key == "Distance willing to travel":
            mapped[key] = _trim_scalar(value)
            kilometers = re.search(r"\b(\d+)\s*(?:km|kilomet(?:er|re)s?)\b", value, re.I)
            if kilometers:
                mapped["Number of km?"] = int(kilometers.group(1))
        elif key == "Preferred age in partner":
            mapped[key] = _trim_scalar(value)
            description = _preferred_age_description(value)
            if description:
                mapped["Preferred age in partner (- years younger to + years older)"] = description
        elif key in {"Are you accepting of a partner with HSV?", "MAY be accepting of partner with HSV"}:
            mapped.update(_hsv_answer(value))
        elif key == "__hsv_acceptance__" and hsv_follow_up_has_context:
            mapped.update(_hsv_answer(value))
        elif key == "Highest education level completed":
            mapped[key] = _trim_scalar(value)
            mapped.update(_education_parts(value))
        elif not key.startswith("__"):
            mapped[key] = _trim_scalar(value) if key in _SCALAR_HEADERS else value
    return mapped
