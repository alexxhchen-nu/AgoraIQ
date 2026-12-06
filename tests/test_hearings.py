"""Congressional hearing transcripts: turns, roles and AgoraIQ records.

The fixture is a verbatim excerpt of GovInfo package CHRG-118hhrg53782
(a U.S. federal government work).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from agoraiq import cli
from agoraiq.demo_site import COPY, build_demo_payload_from_records
from agoraiq.hearings import (
    HearingTurn,
    fetch_hearing_text,
    hearing_records,
    role_of,
    split_turns,
    substantive_turns,
    witness_surnames,
)
from agoraiq.sources import FetchResponse

FIXTURE = Path(__file__).parent / "fixtures" / (
    "hearing_CHRG-118hhrg53782_excerpt.txt"
)


@pytest.fixture(scope="module")
def transcript() -> str:
    return FIXTURE.read_text(encoding="utf-8")


def test_split_turns_finds_every_speaker_in_order(transcript: str) -> None:
    assert [t.speaker for t in split_turns(transcript)] == [
        "Chairman Obernolte",
        "Ms. Stevens",
        "Chairman Obernolte",
        "Ms. Tabassi",
        "Mr. Kratsios",
        "Dr. Bender",
    ]


def test_a_turn_runs_until_the_next_speaker_not_the_next_paragraph(
    transcript: str,
) -> None:
    stevens = split_turns(transcript)[1]
    assert stevens.text.startswith("Thank you, Mr. Chair.")
    # Continuation paragraphs carry no speaker marker but belong to the turn.
    assert "The Science Committee meets." in stevens.text
    assert "So in the grand tradition of this Committee" in stevens.text


def test_procedural_turns_are_dropped_and_substance_kept(
    transcript: str,
) -> None:
    kept = substantive_turns(split_turns(transcript))
    # Dropped: "The joint hearing will come to order..." (22 words) and
    # "Thank you, Ms. Stevens." (4 words).
    assert [t.speaker for t in kept] == [
        "Ms. Stevens",
        "Ms. Tabassi",
        "Mr. Kratsios",
        "Dr. Bender",
    ]


def test_witnesses_are_read_from_the_hearing_witness_list(
    transcript: str,
) -> None:
    assert witness_surnames(transcript) == {
        "Tabassi",
        "Kratsios",
        "Bender",
        "Watney",
    }


# Verbatim from CHRG-115hhrg31118 (House), trailing spaces removed:
# capital heading, no colon.
HOUSE_CAPS_WITNESSES = """\
                               WITNESSES
Mr. Gary Shapiro, President, Consumer Technology Association
    Oral Statement...............................................     4
Mr. Jack Clark, Director, OpenAI
    Oral Statement...............................................    12
Dr. Ben Buchanan, Postdoctoral Fellow, Cyber Security Project,
  Science, Technology, and Public Policy Program, Belfer Center
    Oral Statement...............................................    37
      GAME CHANGERS: ARTIFICIAL INTELLIGENCE PART III, ARTIFICIAL
                     INTELLIGENCE AND PUBLIC POLICY
"""

# Verbatim from CHRG-118shrg52785 (Senate), trailing spaces removed: no
# honorifics, a date line, an
# alphabetical list; the "Statement submitted by" line is a later section
# and must not make Senator Paul a witness.
SENATE_WITNESSES = """\
                               WITNESSES
                         TUESDAY, MAY 16, 2023
Lynne E. Parker, Ph.D., Associate Vice Chancellor and Director,
  AI for Tennessee Initiative, University of Tennessee...........     5
Taka Ariga, Chief Data Scientist, U.S. Government Accountability
  Office.........................................................     7
Daniel E. Ho, Professor, Stanford Law School.....................     8
                     Alphabetical List of Witnesses
Ariga, Taka:
    Testimony....................................................     7
                                APPENDIX
Statement submitted by Senator Paul, Ranking Member..............    90
"""


def test_witnesses_are_read_from_a_capital_heading_without_colon() -> None:
    assert witness_surnames(HOUSE_CAPS_WITNESSES) == {
        "Shapiro",
        "Clark",
        "Buchanan",
    }


def test_witnesses_without_honorifics_and_later_sections_ignored() -> None:
    assert witness_surnames(SENATE_WITNESSES) == {"Parker", "Ariga", "Ho"}


def test_a_one_letter_typo_in_the_witness_list_still_marks_a_witness() -> None:
    # CHRG-115hhrg30297 lists "Mr. Keith Nadasone" in its contents but the
    # transcript (and his introduction) say "Mr. Nakasone".
    witnesses = witness_surnames(
        "                               WITNESSES\n"
        "Mr. Keith Nadasone, Deputy Assistant Commissioner, Acquisition, \n"
    )
    nakasone = HearingTurn(speaker="Mr. Nakasone", text="x")
    member = HearingTurn(speaker="Mr. Connolly", text="x")
    assert role_of(nakasone, witnesses) == "witness"
    assert role_of(member, witnesses) == "committee_member"


def test_records_give_roles_and_never_a_speaker_name(transcript: str) -> None:
    records = hearing_records(
        transcript, package_id="CHRG-118hhrg53782", title="AI risk hearing"
    )
    assert [r["group"] for r in records] == [
        "committee_member",
        "witness",
        "witness",
        "witness",
    ]
    surnames = ("Obernolte", "Stevens", "Tabassi", "Kratsios", "Bender")
    for record in records:
        role_fields = (record["speaker"], record["group"])
        assert not any(n in f for n in surnames for f in role_fields)
        assert record["metadata"]["package_id"] == "CHRG-118hhrg53782"
        assert record["sanitized_text"] == record["text"]


def test_the_chair_is_recognised_by_title() -> None:
    chair = HearingTurn(speaker="Chairman Obernolte", text="x")
    assert role_of(chair, witnesses=set()) == "chair"


def test_fetch_hearing_text_gets_the_htm_with_the_key_in_a_header() -> None:
    calls: list[tuple[str, dict[str, str]]] = []

    def fetcher(
        url: str,
        headers: dict[str, str],
        max_bytes: int,
        body: bytes | None = None,
    ) -> FetchResponse:
        del max_bytes, body
        calls.append((url, dict(headers)))
        html = "<html><body><pre>    Mr. Doe. Cost &amp; risk.</pre></html>"
        return FetchResponse(url=url, content=html.encode("utf-8"))

    text = fetch_hearing_text(
        "CHRG-1",
        api_key="KEY-123",
        fetcher=fetcher,
        dns_resolver=lambda host: ["93.184.216.34"],
    )
    ((url, headers),) = calls
    assert url == "https://api.govinfo.gov/packages/CHRG-1/htm"
    assert headers["X-Api-Key"] == "KEY-123"
    assert "KEY-123" not in url
    assert text == "    Mr. Doe. Cost & risk."


def test_hearing_records_feed_the_demo_payload(transcript: str) -> None:
    records = hearing_records(
        transcript, package_id="CHRG-118hhrg53782", title="AI risk hearing"
    )
    payload = build_demo_payload_from_records(
        records,
        dataset={"id": "CHRG-118hhrg53782", "kind": "public_hearing"},
        seeds=(42, 7),
        strategies=("framing_shock", "norm_broadcast"),
    )
    assert payload["dataset"]["kind"] == "public_hearing"
    assert payload["dataset"]["document_count"] == len(records)
    assert payload["groups"], "real hearing text yields coded concerns"
    assert [s["strategy"] for s in payload["scenarios"]] == [
        "framing_shock",
        "norm_broadcast",
    ]
    by_doc = {r["doc_id"]: r for r in records}
    for group in payload["groups"]:
        for quote in group["quotes"]:
            source = by_doc[quote["doc_id"]]["sanitized_text"]
            assert source[quote["start"] : quote["end"]] == quote["text"]
            assert quote["role"]["group"] in {
                "chair",
                "committee_member",
                "witness",
            }
            assert f"group.{quote['role']['group']}" in COPY["en"]


def test_cli_hearings_writes_role_only_jsonl(
    transcript: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # No network and no real config: search, download and key are faked.
    monkeypatch.setattr(cli, "resolve_api_key", lambda name: "TEST-KEY")
    monkeypatch.setattr(
        cli,
        "search_hearings",
        lambda query, limit, api_key: [
            {"packageId": "CHRG-118hhrg53782", "title": "AI risk hearing"}
        ],
    )
    monkeypatch.setattr(
        cli, "fetch_hearing_text", lambda package_id, api_key: transcript
    )
    out_dir = tmp_path / "corpus"
    res = CliRunner().invoke(
        cli.app,
        ["hearings", "--query", "artificial intelligence", "--count", "1",
         "--out", str(out_dir)],
    )
    assert res.exit_code == 0, res.stdout
    lines = (out_dir / "hearings.jsonl").read_text(encoding="utf-8")
    rows = [json.loads(line) for line in lines.splitlines()]
    assert [r["group"] for r in rows] == [
        "committee_member",
        "witness",
        "witness",
        "witness",
    ]
    assert "Tabassi" not in json.dumps([r["speaker"] for r in rows])


def test_demo_site_builds_from_a_hearing_corpus(
    transcript: str, tmp_path: Path
) -> None:
    corpus = tmp_path / "hearings.jsonl"
    records = hearing_records(
        transcript, package_id="CHRG-118hhrg53782", title="AI risk hearing"
    )
    corpus.write_text(
        "".join(json.dumps(r) + "\n" for r in records), encoding="utf-8"
    )
    out_dir = tmp_path / "site"
    res = CliRunner().invoke(
        cli.app,
        ["demo-site", "--corpus", str(corpus), "--out", str(out_dir)],
    )
    assert res.exit_code == 0, res.stdout
    html = (out_dir / "index.html").read_text(encoding="utf-8")
    assert '"kind": "public_hearing"' in html
    assert COPY["en"]["ui.study_title_public"] in html


def test_a_recess_note_does_not_end_the_hearing() -> None:
    # Constructed: hearings can pause with "[Whereupon, ... recessed.]" and
    # resume; only adjournment ends the live session.
    words = " ".join(["word"] * 45)
    text = (
        f"    Mr. Alpha. {words}\n"
        "    [Whereupon, at 11:02 a.m., the Committee recessed.]\n"
        f"    Ms. Beta. {words}\n"
        "    [Whereupon, at 1:15 p.m., the Committee was adjourned.]\n"
        f"    Mr. Gamma. {words}\n"
    )
    assert [t.speaker for t in split_turns(text)] == ["Mr. Alpha", "Ms. Beta"]


def test_cli_hearings_skips_a_hearing_that_fails_to_download(
    transcript: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cli, "resolve_api_key", lambda name: "TEST-KEY")
    monkeypatch.setattr(
        cli,
        "search_hearings",
        lambda query, limit, api_key: [
            {"packageId": "CHRG-broken", "title": "Broken"},
            {"packageId": "CHRG-118hhrg53782", "title": "AI risk hearing"},
        ],
    )

    def fetch(package_id: str, api_key: str) -> str:
        if package_id == "CHRG-broken":
            raise RuntimeError("HTTP Error 503: Service Unavailable")
        return transcript

    monkeypatch.setattr(cli, "fetch_hearing_text", fetch)
    out_dir = tmp_path / "corpus"
    res = CliRunner().invoke(
        cli.app, ["hearings", "--count", "2", "--out", str(out_dir)]
    )
    assert res.exit_code == 0, res.stdout
    assert "Skipped CHRG-broken" in res.stdout
    rows = (out_dir / "hearings.jsonl").read_text(encoding="utf-8")
    assert len(rows.splitlines()) == 4


def test_nothing_after_adjournment_is_a_turn(transcript: str) -> None:
    turns = split_turns(transcript)
    assert "Whereupon" not in turns[-1].text
    tail = transcript + "\n    Ms. Tabassi. Appendix answer, not speech.\n"
    assert len(split_turns(tail)) == len(turns)
