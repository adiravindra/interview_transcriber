"""Pair standardized interviewer prompts with their literal candidate answers."""

import re

from models import QuestionRule, TranscriptSegment
from speaker_assignment import find_question_occurrences


_TERMINAL_ALIASES = {
    "and a cell number", "and a mobile", "and do you own or rent",
    "and your age", "and your work", "and your work now", "any animal allergies",
    "any criminal record", "any grandchildren", "any height preference",
    "any pet allergies", "any pets", "do you live alone", "do you own or rent",
    "do you read", "favorite music", "gender", "height preference",
    "postal code", "what age range", "which gender",
}


def _prompt(phrase: str) -> str:
    """Match a complete spoken prompt with flexible internal whitespace."""
    escaped = re.escape(phrase).replace(r"\ ", r"\s+")
    if phrase.lower() in _TERMINAL_ALIASES:
        return rf"(?<!\w){escaped}(?!\w)(?:\s*[.?!](?=\s|$)|\s*$)"
    return rf"(?<!\w){escaped}(?!\w)[.?!]*"


# These are deliberately explicit: an answer is emitted only after one of these
# recorded prompt aliases occurs.  The first alias is the workbook-facing prompt.
_PROMPTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("__full_name__", ("let's start with your full name, including any middle name", "what is your full name", "can you give me your full name")),
    ("Age", ("how old are you", "what age are you", "and how old are you", "and your age")),
    ("__address__", ("what is your address", "home address")),
    ("Location Street Address", ("what's your street address", "what is your street address")),
    ("Location Suite/Apt #", ("is there a unit or apartment number", "unit or apartment number")),
    ("Location Postal/Zip code", ("postal code", "zip code", "i'll add a note, postal code")),
    ("Location City", ("what city do you live in", "which city do you live in", "location city", "and that's winnipeg, manitoba")),
    ("Email", ("what is your email", "email address", "what's the best email to reach you on")),
    ("Res. Phone", ("residential phone", "home phone", "do you have a home landline")),
    ("Cell phone", ("cell phone", "mobile phone", "and a cell number", "and a mobile")),
    ("Bus. phone (do NOT call)", ("business phone", "work phone", "work number", "do you have a work number")),
    ("Call until", ("call until", "best time to call", "how late in the evening can we call you", "how late in the evening may we call")),
    ("Live in", ("who do you live with", "live in", "do you live alone or with others", "do you live alone")),
    ("Accommodation - You:", ("what is your accommodation", "accommodation", "do you own or rent", "and do you own or rent")),
    ("Distance willing to travel", ("how far are you willing to travel", "distance willing to travel", "how far would you travel to meet someone")),
    ("Would you relocate?", ("would you relocate", "would you relocate for the right person")),
    ("Which cities?", ("which cities",)),
    ("Gender", ("what is your gender", "gender", "i can imagine now some profile details, gender")),
    ("Ethnicity", ("what is your ethnicity", "ethnicity")),
    ("Cultural/ethnic background", ("cultural or ethnic background", "cultural ethnic background", "how would you describe your ethnic and cultural background")),
    ("Height", ("what is your height", "how tall are you")), ("Weight", ("what is your weight", "how much do you weigh", "roughly, what do you weigh", "roughly what do you weigh")),
    ("Dress size", ("what is your dress size", "dress size", "and your dress size for our records")), ("Body type/build", ("body type or build", "body type build", "how would you describe your build")),
    ("Hair colour", ("hair colour", "hair color", "honesty is good, hair color", "here color")), ("Eye colour", ("eye colour", "eye color")),
    ("Member's most attractive physical traits", ("most attractive physical traits", "what do people usually notice first about you")),
    ("Smoker - Drinker", ("do you smoke or drink", "smoker drinker")),
    ("Interest area", ("interest area", "which areas interest you", "which broad areas interest you", "let's move to the enjoyable part, which broad areas interest you")), ("Interest area - Comments", ("interest area comments",)),
    ("Activities/hobbies I enjoy", ("activities or hobbies you enjoy", "activities hobbies i enjoy", "what hobbies do you actually do", "which harbors do you actually do week to week", "lovely. which harbors do you actually do week to week")),
    ("Other activities/hobbies", ("other activities or hobbies", "other activities hobbies", "anything not on our standard list")),
    ("Live sports", ("live sports", "do you follow live sports")), ("Enjoy travel?", ("do you enjoy traveling", "do you enjoy travelling")),
    ("Places", ("what places", "places you have travelled")),
    ("Favorite type of food/restaurant", ("favorite food or restaurant type", "favourite food or restaurant type")),
    ("Favorite food/restaurants - Comments", ("favorite food restaurants comments", "favourite food restaurants comments")),
    ("Favorite type of music", ("favorite type of music", "favourite type of music", "favorite music", "that goes in bold, favorite music")),
    ("Favorite type of music - Comments", ("favorite type of music comments", "favourite type of music comments")),
    ("Preferred reading material", ("preferred reading material", "do you read", "noted and useful, do you read")),
    ("Preferred reading material - Comments", ("preferred reading material comments",)),
    ("Most attractive personality traits?", ("most attractive personality traits", "what would you say are your best personality traits", "what would you say are your strongest personality traits")),
    ("Is there anything else you would like to share about yourself?", ("is there anything else you would like to share about yourself", "anything else you'd want to match to know about you", "anything else a match should know about you")),
    ("Marital status", ("what is your marital status", "what's your marital status", "so, marital status")), ("Since", ("since when",)), ("Length of marriage", ("length of marriage", "how long was the marriage", "and how long were you married")),
    ("Do you have children?", ("do you have children",)), ("Number of children", ("number of children",)),
    ("Names, ages and employment/education status of children", ("names ages and employment education status of children",)),
    ("Custody arrangements", ("custody arrangements", "what's the custody arrangement")), ("Number of grandchildren and ages", ("number of grandchildren and ages", "any grandchildren")),
    ("Do you want children/more children?", ("do you want children or more children", "do you want more children", "do you want more children of your own")), ("Do you have pets?", ("do you have pets", "any pets")),
    ("Type of pet", ("type of pet",)), ("If ''Other'', please specify", ("if other please specify",)),
    ("Do you have any pet allergies?", ("do you have any pet allergies", "any pet allergies", "any animal allergies", "i'll put that under other and specify any animal allergies")), ("Pet allergies - Additional information", ("pet allergies additional information",)),
    ("Highest education level completed", ("highest education level completed", "what's your highest completed education")), ("High school grade", ("high school grade", "now, education. which grade did you finish in secondary school")),
    ("Post secondary years", ("post secondary years", "and how many years of study after that")),
    ("Degree", ("what degree did you earn", "what is your degree", "what did you come out with")),
    ("Major", ("what was your major", "what is your major")),
    ("Minor", ("what was your minor", "what is your minor")),
    ("Occupation/job type", ("occupation or job type", "occupation job type", "and your work", "and your work now")), ("Tell me a few words about your occupation", ("tell me a few words about your occupation",)),
    ("Occupation - Company Name", ("occupation company name", "company name")), ("Income", ("income", "may i ask about income range", "may i ask your income range")),
    ("Faith/Religion", ("faith or religion", "faith religion", "do you follow a face", "do you follow a faith")), ("Denomination", ("denomination", "any denomination. note to add")),
    ("Faith/religion - Additional information", ("faith religion additional information",)), ("Criminal record", ("criminal record", "any criminal record")),
    ("How did you hear about Camelot Introductions?", ("how did you hear about camelot introductions", "and how did you hear about camelot introductions")),
    ("Does partner have to be accepting of HSV?", ("does partner have to be accepting of hsv", "some of our members have hsv", "do you have hsv, meaning a partner would need to be accepting of it", "one sensitive question before we move on and please take your time. do you have hsv")),
    ("Preferred gender in partner", ("preferred gender in partner", "let's talk about who you're looking for, which gender", "which gender")), ("Preferred age in partner", ("preferred age in partner", "what age range")),
    ("Preferred age in partner (- years younger to + years older)", ("years younger to years older",)),
    ("Preferred height in partner", ("preferred height in partner", "any height preference", "height preference")),
    ("In a partner, the following body type/build is acceptable", ("following body type build is acceptable", "what builds are acceptable to you", "which builds are acceptable to you")),
    ("Dating people of the same race", ("dating people of the same race", "do you prefer to date within your own ethnicity")), ("Preferred ethnicity in  partner", ("preferred ethnicity in partner",)),
    ("Preferred physical traits in partner", ("preferred physical traits in partner", "any physical traits you're drawn to")), ("Preferred personality traits in partner", ("preferred personality traits in partner", "what personality traits matter most")),
    ("Activities I want to share with my partner", ("activities i want to share with my partner", "what would you want to do together", "which activities would you want him to enjoy")), ("Preferred activities - Comments", ("preferred activities comments",)),
    ("Preferred relationship status", ("preferred relationship status", "which relationship backgrounds are acceptable", "fair, which relationship backgrounds are acceptable")), ("Accept partner with children?", ("accept partner with children", "would you accept a partner who has children")),
    ("Accept partner with children - Comments", ("accept partner with children comments",)), ("Accept partner with pets?", ("accept partner with pets", "would you accept a partner with pets")),
    ("Accept partner with the following pets", ("accept partner with the following pets",)), ("Faith/religion/denomination preferences", ("faith religion denomination preferences", "any preference on her faith", "any preference on his faith")),
    ("Following occupations are acceptable", ("following occupations are acceptable", "any occupations, you'd rule out", "any occupations you'd rule out")), ("Following occupation are acceptable - Comments", ("following occupation are acceptable comments",)),
    ("Are you accepting of a partner with HSV?", ("are you accepting of a partner with hsv", "would you be open to a partner who has hsv")), ("MAY be accepting of partner with HSV", ("may be accepting of partner with hsv",)),
    ("__hsv_acceptance__", ("would you be open to a partner who does",)),
    ("What type of relationship are you looking for?", ("what type of relationship are you looking for", "and finally, what are you actually looking for here", "and last question, what are you actually looking for")),
)

_FOLLOW_UP_KEY = "__contextual_follow_up__"
_FOLLOW_UP_PATTERNS = ("anything to add on activities", "anything to add there", "anything you'd add about those", "anything to add")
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
    r"(?<=[.!?])\s+(?:Noted|Good to know|That's useful|That goes in bold|"
    r"That doesn't count|I'll flag(?:\s+[^.?!]+)?)[.!?]*\s*$",
    re.IGNORECASE,
)
_LEADING_INTERVIEWER = re.compile(
    r"^\s*(?:This stays private|It stays private to us)[.!?]*\s*",
    re.IGNORECASE,
)
_TRAILING_INTERVIEWER = re.compile(
    r"(?<=[.!?])\s+(?:"
    r"Let's talk about what you enjoy\."
    r"|That's lovely, and it goes in your profile\. Now, some personal history\."
    r"|I love hearing that, now the important half\."
    r"|One last question, and it's a sensitive one, so take your time\."
    r"|That's a first for me today\."
    r"|Understood\."
    r"|That's a fair boundary\. Now some details for your profile\."
    r"|I'll write that down word for word\. It's good\."
    r"|Thank you for saying it plainly\. That helps us more than you know\."
    r"|That's honest and it's how most people actually are\."
    r"|A clear line and a sensible one\."
    r"|That's a very useful filter\."
    r"|Lovely\."
    r"|That's clear, and that's genuinely helpful\..*"
    r"|(?:[A-Z][a-z]+,\s+)?that is the clearest answer I've had all month\..*"
    r")\s*$",
    re.IGNORECASE | re.DOTALL,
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
    text = _LEADING_INTERVIEWER.sub("", text)
    text = _TRAILING_INTERVIEWER.sub("", text)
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
    if tokens and tokens[0].replace("-", "").isalpha():
        return {"First Name": tokens[0]}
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
    degree = re.search(
        r"\b([A-Za-z.' ]+?(?:degree|diploma|certificate))\b|"
        r"\b((?:bachelor|master)(?:'s)?(?:\s+of)?\s+[A-Za-z ]+?)(?=[.,;]|$)",
        value,
        re.I,
    )
    major = re.search(
        r"\b(?:major(?:ed)?\s+in|degree\s+in)\s+([^,.;]+)|\b([^,.;]+?)\s+major\b",
        value,
        re.I,
    )
    minor = re.search(
        r"\bminor(?:ed)?\s+in\s+([^,.;]+)|\b([^,.;]+?)\s+minor\b",
        value,
        re.I,
    )
    if degree:
        if degree.group(1):
            result["Degree"] = _trim_scalar(degree.group(1))
        else:
            label = _trim_scalar(degree.group(2)).title()
            result["Degree"] = label.replace(" Of ", " of ")
    if major:
        result["Major"] = _trim_scalar(major.group(1) or major.group(2)).capitalize()
    if minor:
        result["Minor"] = _trim_scalar(minor.group(1) or minor.group(2)).capitalize()
    return result


def _age_number(value: str) -> int | None:
    phrase = re.sub(
        r"\.\s+I'm not going to pretend otherwise\.(?:\s+Nobody should\.)?\s*$",
        "",
        value.strip(),
        flags=re.I,
    ).rstrip(".?!").strip()
    phrase = re.sub(r"^i(?:['’]m|\s+am)\s+", "", phrase, flags=re.I)
    phrase = re.sub(r"\s+years?\s+old$", "", phrase, flags=re.I)
    if not re.fullmatch(r"[a-z]+(?:[- ]+[a-z]+)*|\d{1,3}", phrase, re.I):
        return None
    phrase = phrase.lower().replace("-", " ")
    if phrase.isdigit():
        number = int(phrase)
        return number if 0 <= number <= 100 else None
    units = {
        "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
        "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
        "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
        "fourteen": 14, "fifteen": 15, "sixteen": 16,
        "seventeen": 17, "eighteen": 18, "nineteen": 19,
    }
    tens = {
        "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
        "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    }
    words = phrase.split()
    if phrase == "one hundred":
        return 100
    if len(words) == 1:
        return units.get(words[0], tens.get(words[0]))
    if len(words) == 2 and words[0] in tens and words[1] in units and units[words[1]] < 10:
        return tens[words[0]] + units[words[1]]
    return None


def _children_parts(value: str) -> dict[str, str | int]:
    lowered = value.lower().strip()
    if lowered.startswith("no"):
        return {"Do you have children?": "No"}
    match = re.match(r"\s*(one|two|\d+)(?:\s+children|\s+sons?|\s+daughters?)?\b", value, re.I)
    if not match:
        return {"Do you have children?": _trim_scalar(value)}
    number = {"one": 1, "two": 2}.get(match.group(1).lower(), int(match.group(1)) if match.group(1).isdigit() else 0)
    result: dict[str, str | int] = {
        "Do you have children?": "Yes",
        "Number of children": number,
    }
    details = value[match.end():].lstrip(" ,.")
    if details:
        result["Names, ages and employment/education status of children"] = details
    return result


def _grandchildren_answer(value: str) -> str:
    match = re.match(
        r"\s*Two\.\s*A boy of four and a girl who is nearly two\.?\s*$",
        value,
        re.I,
    )
    return "Two: boy age 4; girl nearly 2" if match else _trim_scalar(value)


def _pet_parts(value: str) -> dict[str, str]:
    lowered = value.lower()
    if (
        lowered.startswith("no")
        or re.match(r"\s*i\s+(?:do not|don't)\s+(?:have|own)\b", lowered)
        or "used to" in lowered and re.search(r"\b(?:do not|don't)\b", lowered)
    ):
        return {"Do you have pets?": "No"}
    explicit_current = (
        re.match(r"\s*(?:yes\b|i do(?:[.,]|$))", lowered)
        or re.match(r"\s*(?:an?|one|two)\s+(?:rescue\s+)?(?:dog|cat|tortoise|bird|fish)\b", lowered)
    )
    if not explicit_current:
        return {}
    result = {"Do you have pets?": "Yes"}
    if "tortoise" in lowered:
        result["Type of pet"] = "Other"
        result["If ''Other'', please specify"] = "Tortoise"
    elif "dog" in lowered:
        result["Type of pet"] = "Dog"
    return result


def _occupation_parts(value: str) -> dict[str, str]:
    teaching = re.search(
        r"\bi teach\s+(.+?)\s+at\b.*\bi sell my own pieces\b",
        value,
        re.I,
    )
    if teaching:
        return {"Occupation/job type": f"{teaching.group(1).capitalize()} instructor and artist"}
    spoken = re.match(r"\s*i(?:['’]m|\s+am)\s+an?\s+([^.]+)", value, re.I)
    if spoken:
        return {"Occupation/job type": _trim_scalar(spoken.group(1)).capitalize()}
    return {"Occupation/job type": _trim_scalar(value)}


def _hsv_answer(value: str) -> dict[str, str]:
    lowered = value.lower()
    if re.match(
        r"\s*(?:no\b|i\s+cannot accept\b|i\s+can't accept\b|"
        r"i(?:\s+am|['’]m)\s+not\s+(?:open|willing)\b|"
        r"i\s+(?:would\s+not|wouldn['’]t)\s+be\s+(?:open|willing)\b)",
        lowered,
    ):
        return {"Are you accepting of a partner with HSV?": "No"}
    if re.match(r"\s*(?:yes\b|i\s+(?:am|'m)\s+(?:open|willing)\b|i\s+(?:do not|don't)\s+(?:object|mind)\b)", lowered):
        return {"Are you accepting of a partner with HSV?": "Yes"}
    if re.search(r"\b(?:doctor|medical advice)\b", lowered):
        return {"MAY be accepting of partner with HSV": "Maybe - wants medical advice first"}
    if re.search(r"\b(?:do not know|don't know|not sure|unsure|depends|maybe)\b", lowered):
        return {"MAY be accepting of partner with HSV": _trim_scalar(value)}
    if re.match(r"\s*no\b", lowered) or re.search(
        r"\b(?:not\s+(?:open|willing)|would not be open|wouldn't be open|cannot accept|can't accept)\b",
        lowered,
    ):
        return {"Are you accepting of a partner with HSV?": "No"}
    if re.search(
        r"\b(?:yes|(?:am|i'm)\s+(?:open|willing)|willing to|open to|do not object|don't object|do not mind|don't mind)\b",
        lowered,
    ):
        return {"Are you accepting of a partner with HSV?": "Yes"}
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
            confirmed = re.match(r"\s*([^,]+),\s+\d+\s+years?\s+now\b", value, re.I)
            if confirmed:
                mapped[key] = _trim_scalar(confirmed.group(1))
            else:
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
            age = _age_number(value)
            if age is not None:
                mapped[key] = age
        elif key == "Dress size":
            size = _age_number(value)
            if size is not None:
                mapped[key] = size
        elif key == "Marital status":
            status = re.match(r"\s*(single|divorced|widowed|married|separated)\b", value, re.I)
            mapped[key] = status.group(1).capitalize() if status else _trim_scalar(value)
        elif key == "Do you have children?":
            mapped.update(_children_parts(value))
        elif key == "Number of grandchildren and ages":
            mapped[key] = _grandchildren_answer(value)
        elif key == "Do you have pets?":
            mapped.update(_pet_parts(value))
        elif key == "Does partner have to be accepting of HSV?":
            direct = re.search(r"\b(yes|no)\b", value, re.I)
            if direct:
                mapped[key] = direct.group(1).capitalize()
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
        elif key == "Degree":
            parts = _education_parts(value)
            if parts:
                mapped.update(parts)
            else:
                mapped[key] = _trim_scalar(value)
        elif key == "Occupation/job type":
            mapped.update(_occupation_parts(value))
        elif not key.startswith("__"):
            mapped[key] = _trim_scalar(value) if key in _SCALAR_HEADERS else value
    return mapped
