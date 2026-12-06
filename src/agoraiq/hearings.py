"""Congressional hearing transcripts (GovInfo CHRG) as AgoraIQ corpus records.

GPO transcripts mark each new speaker with an indented "Chairman Smith.",
"Mr. Jones.", "Ms. Lee." or "Dr. Park." at the start of a line; paragraphs
without a marker continue the current speaker. The live session ends at
"[Whereupon ...]"; appendices after it are not speech.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Any

from agoraiq.sources import (
    MAX_FILE_BYTES,
    DnsResolver,
    HttpFetcher,
    _default_dns_resolver,
    default_fetcher,
    validate_public_url,
)

GOVINFO_PACKAGE_URL = "https://api.govinfo.gov/packages/{package_id}/htm"
_PACKAGE_ID = re.compile(r"^CHRG-[0-9A-Za-z]+$")
_TAG = re.compile(r"<[^>]+>")

_TURN_MARKER = re.compile(
    r"^ {4}((?:Chairman|Chairwoman|Senator|Mr\.|Ms\.|Mrs\.|Dr\.)"
    r" [A-Z][A-Za-z'\-]+)\. ",
    re.MULTILINE,
)
# Only adjournment ends the live session; "[Whereupon ... recessed.]" does not.
_ADJOURNED = re.compile(r"\[Whereupon[^\]]*adjourn", re.IGNORECASE)


@dataclass(frozen=True)
class HearingTurn:
    """One speaker's uninterrupted turn, whitespace normalised."""

    speaker: str
    text: str


# "Witnesses:" (House), "WITNESSES" (House/Senate), and the Senate's
# "Alphabetical List of Witnesses" ("Ariga, Taka:").
_WITNESS_HEADING = re.compile(
    r"^\s*(?:witnesses:?|alphabetical list of witnesses)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_HONORIFIC = re.compile(r"^(?:Mr\.|Ms\.|Mrs\.|Dr\.|Hon\.|The Honorable)\s+")
_SURNAME = re.compile(r"^[A-Z][A-Za-z'\-]+$")
_WITNESS_LIST_END = re.compile(r"^(?:Discussion|Appendix)")

MIN_SUBSTANTIVE_WORDS = 40


def fetch_hearing_text(
    package_id: str,
    *,
    api_key: str,
    fetcher: HttpFetcher | None = None,
    dns_resolver: DnsResolver = _default_dns_resolver,
) -> str:
    """Download a hearing's plain-text transcript from GovInfo."""
    if not _PACKAGE_ID.match(package_id):
        raise ValueError(f"Not a GovInfo hearing package id: {package_id!r}")
    url = GOVINFO_PACKAGE_URL.format(package_id=package_id)
    validate_public_url(url, dns_resolver=dns_resolver)
    fetch = fetcher or default_fetcher(dns_resolver)
    # The key travels only in a header, never in the URL.
    resp = fetch(url, {"X-Api-Key": api_key}, MAX_FILE_BYTES)
    page = resp.content.decode("utf-8", "replace")
    return html.unescape(_TAG.sub("", page))


def _is_section_heading(line: str) -> bool:
    """A centred capital heading ("APPENDIX", the hearing title).

    Date lines ("TUESDAY, MAY 16, 2023") contain digits and do not count.
    """
    text = line.strip()
    return (
        line.startswith(" " * 8)
        and any(c.isalpha() for c in text)
        and text == text.upper()
        and not any(c.isdigit() for c in text)
    )


def _entry_surname(line: str) -> str | None:
    """Surname from a column-0 witness entry, else None.

    "Mr. Gary Shapiro, President" -> Shapiro; "Lynne E. Parker, Ph.D.,"
    -> Parker; "Ariga, Taka:" -> Ariga.
    """
    if not line or line[0].isspace() or "," not in line:
        return None
    name = _HONORIFIC.sub("", line.split(",", 1)[0].strip().rstrip(":"))
    words = name.split()
    if not words or not _SURNAME.match(words[-1]):
        return None
    return words[-1]


def witness_surnames(transcript: str) -> set[str]:
    """Surnames from the table of contents witness lists.

    Only the front matter (before the first speaker turn) is read, and each
    list stops at the next section heading, so names in transcript text or
    in later sections ("Statement submitted by Senator Paul") never count.
    """
    first_turn = _TURN_MARKER.search(transcript)
    front = transcript[: first_turn.start()] if first_turn else transcript
    names: set[str] = set()
    for heading in _WITNESS_HEADING.finditer(front):
        for line in front[heading.end() :].splitlines()[1:]:
            if _WITNESS_LIST_END.match(line) or _is_section_heading(line):
                break
            surname = _entry_surname(line)
            if surname:
                names.add(surname)
    return names


def _one_letter_apart(a: str, b: str) -> bool:
    """True if a and b differ by one substitution, insertion or deletion."""
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    short, long_ = sorted((a, b), key=len)
    return any(long_[:i] + long_[i + 1 :] == short for i in range(len(long_)))


def _is_witness(surname: str, witnesses: set[str]) -> bool:
    """Exact match, or a one-letter typo for surnames of 5+ letters.

    GPO contents pages occasionally misspell a witness ("Nadasone" for
    "Nakasone" in CHRG-115hhrg30297).
    """
    if surname in witnesses:
        return True
    return len(surname) >= 5 and any(
        len(w) >= 5 and _one_letter_apart(surname, w) for w in witnesses
    )


def role_of(turn: HearingTurn, witnesses: set[str]) -> str:
    """chair, witness or committee_member; never the person's name."""
    title, _, surname = turn.speaker.partition(" ")
    if title in {"Chairman", "Chairwoman"}:
        return "chair"
    if _is_witness(surname, witnesses):
        return "witness"
    return "committee_member"


def hearing_records(
    transcript: str, *, package_id: str, title: str
) -> list[dict[str, Any]]:
    """Substantive turns as AgoraIQ corpus records, speakers as roles."""
    witnesses = witness_surnames(transcript)
    records: list[dict[str, Any]] = []
    for i, turn in enumerate(
        substantive_turns(split_turns(transcript)), start=1
    ):
        role = role_of(turn, witnesses)
        records.append(
            {
                "doc_id": f"{package_id}-t{i:03d}",
                "text": turn.text,
                "sanitized_text": turn.text,
                "speaker": role,
                "group": role,
                "timestamp": "",
                "metadata": {
                    "dataset_id": package_id,
                    "package_id": package_id,
                    "title": title,
                    "turn": i,
                },
                "gold_codes": [],
            }
        )
    return records


def substantive_turns(
    turns: list[HearingTurn], min_words: int = MIN_SUBSTANTIVE_WORDS
) -> list[HearingTurn]:
    """Drop procedural turns ("Thank you, Ms. Lee.", gavelling in)."""
    return [t for t in turns if len(t.text.split()) >= min_words]


def split_turns(transcript: str) -> list[HearingTurn]:
    """Split a hearing transcript into speaker turns, in order."""
    adjourned = _ADJOURNED.search(transcript)
    body = transcript[: adjourned.start()] if adjourned else transcript
    marks = list(_TURN_MARKER.finditer(body))
    turns: list[HearingTurn] = []
    for i, mark in enumerate(marks):
        stop = marks[i + 1].start() if i + 1 < len(marks) else len(body)
        text = " ".join(body[mark.end() : stop].split())
        turns.append(HearingTurn(speaker=mark.group(1), text=text))
    return turns
