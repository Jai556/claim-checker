"""Small, offline checker for short, declarative English policies."""

import re
from collections.abc import Sequence
from decimal import Decimal


_VERB = re.compile(r"\b(?:is|are|can|may|must|will|takes?|costs?|requires?)\b", re.I)
_SCOPE = re.compile(
    r"\b(?:if|unless|when|only|except|provided|either|neither|or|but|excluding|excluded)\b", re.I
)
_QUALIFIER = re.compile(r"\b(?:for|until|during|with|after|before|on)\b", re.I)
_JOIN = re.compile(r",?\s+and\s+", re.I)
_IMPERATIVE = re.compile(r"^(?:please )?(?:bring|show|keep|provide|present|include)\s+", re.I)
_NEGATION = re.compile(r"\b(?:not|never|cannot)\b|n['’]t\b", re.I)
_HEADING = re.compile(r"\b(?:members|customers|users|subscribers|guests|plans) only[.:]?$", re.I)
_BOUNDARY = re.compile(r"(?<!\bapprox\.)(?<=[.!?])\s+|(?<=\bonly:)\s+|;+", re.I)


def _can_split(sentence: str, parts: list[str]) -> bool:
    if len(parts) < 2 or _SCOPE.search(sentence) or _QUALIFIER.search(sentence):
        return False
    for part in parts:
        if _IMPERATIVE.match(part):
            # "Must not enter and bring a guest" is not permission to bring one.
            if _NEGATION.search(sentence):
                return False
        elif not _VERB.search(part) or _VERB.match(part):
            return False
    return True


def extract_claims(text: str) -> list[str]:
    """Keep a membership heading with each benefit until a new section or blank line."""
    claims = []
    section = heading = ""
    for line in text.splitlines():
        if not line.strip():
            section = heading = ""
            continue
        for index, sentence in enumerate(_BOUNDARY.split(line.strip())):
            sentence = sentence.strip()
            if not re.search(r"\w", sentence):
                continue
            if _HEADING.search(sentence) and not _VERB.search(sentence):
                heading = sentence
                # An aside in ordinary prose applies to the next sentence only.
                if index == 0 or section:
                    section = heading
                continue
            parts = _JOIN.split(sentence)
            for part in parts if _can_split(sentence, parts) else [sentence]:
                claims.append(f"{heading}\n{part}" if heading else part)
            heading = section
    return claims


_TIME_UNIT = r"(?:business day|day|week|month|hour|year|minute)"


def normalize(text: str) -> str:
    # extract_claims keeps the heading on its own line so it cannot be confused
    # with words inside the benefit. Keep the original text for evidence.
    heading, _, body = text.partition("\n")
    if body and _HEADING.search(heading):
        return normalize(heading.rstrip(".:")) + "\n" + normalize(body)
    # Keep word order, qualifications, signs, units, and decimal points.
    text = " ".join(text.casefold().split()).rstrip(".!")
    text = text.replace("’", "'")
    text = re.sub(r"\b(is|are|must|do)n't\b", r"\1 not", text)
    text = re.sub(r"\bcan(?:not|'t)\b", "can not", text)
    # Only rewrite a complete requirement. Never discard qualifiers or negation.
    requirement = re.fullmatch(r"(returns|exchanges) (do not )?require a receipt", text)
    if requirement:
        negation = "not " if requirement[2] else ""
        return f"a receipt is {negation}required for {requirement[1]}"
    # Restrict decimal normalization to money and durations, leaving IDs intact.
    text = re.sub(
        rf"[$£€₹]\d+\.\d+(?![\d.])|(?<![\w.])\d+\.\d+(?= {_TIME_UNIT}s?\b)",
        lambda m: m[0].rstrip("0").rstrip("."),
        text,
    )
    text = re.sub(r"\bat no (?:charge|cost)\b", "free", text)
    return re.sub(r"\bfree of charge\b", "free", text)


# A different exact price or fixed limit conflicts. A different upper bound
# in "ships within N days" is more ambiguous and stays unverified.
_VALUE = re.compile(
    r"(?P<field>.+ costs? |(?:the )?(?:maximum |minimum )?"
    r"[\w -]*(?:fee|price|limit|amount|period|window) is )"
    r"(?P<currency>[$£€₹]?)\s*(?P<number>\d+(?:\.\d+)?)"
    rf"(?: (?P<unit>{_TIME_UNIT}|usd|inr)s?)?"
    r"(?P<condition> (?:if|when|unless|on|during|for|after|before) .+)?"
)


def conflict(left: str, right: str) -> str | None:
    """Recognize narrow conflicts only when the rest of both facts matches."""
    left_scope, _, left = left.rpartition("\n")
    right_scope, _, right = right.rpartition("\n")
    if left_scope != right_scope:
        return None
    for negative, positive in ((left, right), (right, left)):
        if _NEGATION.search(positive) or _SCOPE.search(negative):
            continue
        if len(_NEGATION.findall(negative)) != 1:
            continue
        flipped = re.sub(r"\b(is|are|can|will|must|may) not ", r"\1 ", negative, count=1)
        flipped = re.sub(r"\b(?:do not(?: ever)?|never) ", "", flipped, count=1)
        if flipped != negative and flipped == positive:
            return "The policy states the opposite."

    a, b = _VALUE.fullmatch(left), _VALUE.fullmatch(right)
    fields = ("field", "currency", "unit", "condition")
    if a and b and a.group(*fields) == b.group(*fields):
        # Two exclusions or two possible prices can both be true.
        if _NEGATION.search(a["field"]) or re.search(r"\b(?:may|can|might|could)\b", a["field"]):
            return None
        if Decimal(a["number"]) != Decimal(b["number"]):
            return f"The policy specifies {b['number']} instead of {a['number']}."
    return None


def classify_claim(claim: str, policy: list[tuple[str, str]]) -> dict:
    key = normalize(claim)
    matches = []
    conflicts = []
    for original, fact in policy:
        if key and key == fact:
            matches.append(original)
        elif reason := conflict(key, fact):
            conflicts.append((original, reason))

    if matches and conflicts:
        verdict, evidence = "UNSUPPORTED", [matches[0], conflicts[0][0]]
        reason = "The policy contains conflicting statements. Review both."
    elif matches:
        verdict, evidence = "SUPPORTED", [matches[0]]
        reason = "Matches a policy statement after normalization."
    elif conflicts:
        evidence_text, reason = conflicts[0]
        verdict, evidence = "CONTRADICTED", [evidence_text]
    else:
        verdict, evidence = "UNSUPPORTED", []
        reason = "No matching policy statement found."
    return dict(claim=claim, verdict=verdict, evidence=evidence, reason=reason)


def check_answer(reference: str, answer: str, required: Sequence[str] = ()) -> dict:
    """A required statement is covered only when every part is supported."""
    policy = [(s, normalize(s)) for s in extract_claims(reference)]
    known = {key for _, key in policy}
    requirements = {}
    for fact in required:
        parts = {normalize(part) for part in extract_claims(fact)}
        if not parts or not parts <= known:
            raise ValueError(f"Required fact is absent from the reference: {fact}")
        requirements[fact] = parts

    claims = [classify_claim(s, policy) for s in extract_claims(answer)]
    labels = {c["verdict"] for c in claims}
    if not claims:
        overall = "NO_CLAIMS"
    elif len(labels) == 1:
        overall = claims[0]["verdict"]
    else:
        overall = "MIXED"
    supported = {normalize(c["claim"]) for c in claims if c["verdict"] == "SUPPORTED"}
    return {
        "overall_verdict": overall,
        "claims": claims,
        "missing_required": [fact for fact, parts in requirements.items() if not parts <= supported],
    }
