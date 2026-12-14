"""Regular, non-alternating Turkish noun candidates for the pilot."""

from itertools import product

HIGH_VOWEL = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}
VOWELS = HIGH_VOWEL.keys()
VOICELESS = "çfhkpsşt"
CASES = ("Nom", "Acc", "Dat", "Loc", "Abl", "Gen")
POSSESSORS = (None, "1SG", "2SG", "3SG", "1PL", "2PL", "3PL")
NUMBERS = ("Sing", "Plur")


def last_vowel(word: str) -> str:
    return next(c for c in reversed(word) if c in VOWELS)


def realize(stem: str, template: str) -> str:
    """Recalculate vowel harmony and voicing at each suffix boundary."""
    vowel = last_vowel(stem)
    a = "a" if vowel in "aıou" else "e"
    high = HIGH_VOWEL[vowel]
    d = "t" if stem[-1] in VOICELESS else "d"
    return template.replace("A", a).replace("I", high).replace("D", d)


def inflect(root: str, number: str, possessor: str | None, case: str) -> dict:
    if number not in NUMBERS or possessor not in POSSESSORS or case not in CASES:
        raise ValueError("Unsupported nominal bundle")
    segments = [root]
    morphemes = []

    def add(morpheme: str, template: str):
        morphemes.append(morpheme)
        segments.append(realize("".join(segments), template))

    if number == "Plur":
        add("PL", "lAr")
    if possessor:
        vowel = segments[-1][-1] in VOWELS
        if possessor == "3PL" and number == "Sing":
            # One canonical suffix, but its high vowel harmonizes with lAr.
            plural = realize(root, "lAr")
            add("POSS_3PL", plural + realize(root + plural, "I"))
        elif possessor.startswith("3"):
            add("POSS_" + possessor, "sI" if vowel else "I")
        else:
            consonant = "m" if possessor[0] == "1" else "n"
            ending = "Iz" if possessor.endswith("PL") else ""
            add("POSS_" + possessor, ("" if vowel else "I") + consonant + ending)
    if case != "Nom":
        vowel = segments[-1][-1] in VOWELS
        third = possessor in ("3SG", "3PL")
        template = {"Acc": "I", "Dat": "A", "Gen": "In", "Loc": "DA", "Abl": "DAn"}[case]
        if third or (vowel and case == "Gen"):
            template = "n" + template
        elif vowel and case in ("Dat", "Acc"):
            template = "y" + template
        add(case.upper(), template)

    return {
        "surface": "".join(segments), "segments": segments, "morphemes": morphemes,
        "features": {
            "Number": number, "Case": case,
            "Possession": "Yes" if possessor else "No",
            "Person[psor]": possessor[0] if possessor else None,
            "Number[psor]": {"SG": "Sing", "PL": "Plur"}[possessor[1:]] if possessor else None,
        },
    }


def paradigm(root: str) -> dict:
    return {key: inflect(root, *key) for key in product(NUMBERS, POSSESSORS, CASES)}
