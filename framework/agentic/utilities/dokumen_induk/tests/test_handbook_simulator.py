"""Tests for scripts/handbook_simulator.py without a browser.

python -m pytest framework/agentic/utilities/dokumen_induk/tests -q -p no:cacheprovider

The JavaScript test runs SIM_CORE with Node and compares its numbers and
sentences with the Python ones. It is skipped when node is not installed.
"""

import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import build_handbook as bh  # noqa: E402
import handbook_simulator as hs  # noqa: E402

EXAMPLE = SKILL / "contoh" / "handbook.json"
NODE = shutil.which("node")


def example_simulator() -> dict:
    spec = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    for page in spec["pages"]:
        for section in page["sections"]:
            for block in section["blocks"]:
                if "simulator" in block:
                    return block["simulator"]
    raise AssertionError("the example has no simulator")


def simulator(**changes) -> dict:
    found = {
        "title": "Messages on Saturday",
        "per": "minute",
        "arrivals": "bookings",
        "inputs": [
            {
                "id": "bookings",
                "label": "Bookings",
                "unit": "bookings per minute",
                "value": 180,
                "min": 0,
                "max": 2000,
                "source": "the API board",
            },
            {
                "id": "workers",
                "label": "Workers",
                "unit": "workers",
                "value": 2,
                "min": 1,
                "max": 40,
                "step": 1,
                "source": "deploy/production.yaml",
            },
            {
                "id": "send_s",
                "label": "Time to send one message",
                "unit": "s",
                "value": 10,
                "min": 0.5,
                "max": 30,
                "source": "the queue board",
            },
        ],
        "stages": [
            {
                "label": "Workers",
                "unit": "messages",
                "capacity": "workers * 60 / send_s",
                "queue": 1000,
                "overflow": "Then new messages are dropped.",
            }
        ],
    }
    found.update(changes)
    return found


INPUTS = simulator()["inputs"]
STAGE = simulator()["stages"][0]


def changed(items: list, index: int, **changes) -> list:
    return [
        dict(item, **changes) if number == index else item
        for number, item in enumerate(items)
    ]


def spec_with(block: dict) -> dict:
    return {
        "title": "Test handbook",
        "as_of": "2026-12-20",
        "pages": [
            {
                "slug": "overview",
                "title": "What the system does",
                "lead": "This page explains what the system does.",
                "summary": ["It books plots.", "It sends reminders."],
                "sections": [{"title": "Parts", "blocks": [block]}],
                "history": [{"date": "2026-12-20", "change": "First version."}],
            }
        ],
    }


def problems(sim) -> tuple:
    return bh.check_spec(spec_with({"simulator": sim}), SKILL / "contoh")


def built(sim: dict, folder: Path) -> str:
    plan = bh.prepare(spec_with({"simulator": sim}), folder, folder / "out")
    assert plan.errors == []
    bh.write_site(plan)
    return (folder / "out" / "overview.html").read_text(encoding="utf-8")


def model_and_start(sim: dict) -> tuple:
    return hs.compile_model(sim), {item["id"]: item["value"] for item in sim["inputs"]}


# ---------------------------------------------------------------------------
# Expressions
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("a + b * 2", 7.0),
        ("(a + b) * 2", 8.0),
        ("-(a - b) / 2", 1.0),
        ("a - -b", 4.0),
        ("a / b / 3", 1 / 9),
        ("min(a, b, 10) * 2", 2.0),
        ("max(a, 4) + 0.5", 4.5),
        (12, 12.0),
    ],
)
def test_expressions_follow_the_usual_order(expression, expected):
    code = hs.compile_expression(expression, {"a", "b"})

    assert hs.run(code, {"a": 1.0, "b": 3.0}) == pytest.approx(expected)


@pytest.mark.parametrize(
    ("expression", "message"),
    [
        ("", "tulis rumus atau angka"),
        (True, "tulis rumus atau angka"),
        ("a" + " + a" * 40, "paling banyak 120 huruf"),
        ("a +", "berhenti di tengah"),
        ("a b", "'b' tidak diharapkan"),
        ("a + )", "')' tidak diharapkan"),
        ("(a + b", "kurung ( belum ditutup"),
        ("workers", "'workers' bukan id input"),
        ("a ^ 2", "tanda '^' tidak dikenal"),
        (".5", "tanda '.' tidak dikenal"),
        ("min a", "tulis min(a, b)"),
        ("max(a, b", "tutup max( dengan )"),
    ],
)
def test_bad_expressions_say_how_to_fix_them(expression, message):
    with pytest.raises(ValueError, match=re.escape(message)):
        hs.compile_expression(expression, {"a", "b"})


def test_division_by_zero_matches_javascript():
    def run(expression: str) -> float:
        return hs.run(hs.compile_expression(expression, set()), {})

    assert run("1 / 0") == math.inf
    assert run("-1 / 0") == -math.inf
    assert math.isnan(run("0 / 0"))


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------


def test_the_example_finds_the_jam_and_both_limits():
    model, start = model_and_start(example_simulator())
    result = hs.simulate(model, start)
    api, workers = result["stages"]

    assert (api["gets"], api["capacity"], api["waiting"]) == (180, 1500, 0)
    assert (workers["gets"], workers["capacity"], workers["waiting"]) == (180, 12, 168)
    assert result["jam"] == result["limit"] == 1
    assert result["max_input"] == result["max_output"] == 12
    assert workers["fills_in"] == pytest.approx(10000 / 168)
    assert hs.answer(model, result) == (
        "The jam is Reminder workers: it gets 180 messages per minute but can handle 12. "
        "Max input with nothing waiting: 12 bookings per minute, limited by Reminder "
        "workers. Max output: 12 messages per minute."
    )


def test_only_what_was_handled_reaches_the_next_stage():
    stages = [
        {
            "label": "Front",
            "unit": "bookings",
            "capacity": "workers * 10",
            "overflow": "They wait.",
        },
        {
            "label": "Back",
            "unit": "messages",
            "capacity": "workers * 60 / send_s",
            "factor": 2,
            "overflow": "They wait.",
        },
    ]
    model, start = model_and_start(simulator(stages=stages))
    result = hs.simulate(model, start)
    text = hs.answer(model, result)

    assert [stage["gets"] for stage in result["stages"]] == [180, 40]
    assert (result["jam"], result["limit"]) == (0, 1)
    assert (result["max_input"], result["max_output"]) == (6, 12)
    assert (
        "The jam is Front: it gets 180 bookings per minute but can handle 20." in text
    )
    assert "Work also waits at Back." in text
    assert "6 bookings per minute, limited by Back." in text


def test_with_enough_capacity_nothing_waits():
    model, start = model_and_start(simulator())
    result = hs.simulate(model, dict(start, bookings=10))
    card = hs.stage_texts(model, result, 0)

    assert result["jam"] is None
    assert hs.answer(model, result).startswith("Nothing waits with these values.")
    assert (card["load"], card["width"], card["wait"]) == (
        "Load 83%",
        "83%",
        "Nothing waits.",
    )


def test_numbers_and_times_read_like_the_page():
    assert hs.number(7200.0) == "7,200"
    assert hs.number(12.25) == "12.3"
    assert hs.number(0.5) == "0.5"
    assert hs.number(math.inf) == "no limit"
    assert hs.percent(15.0) == "1,500%"
    assert hs.duration(10000 / 168, 60) == "60 minutes"
    assert hs.duration(1, 1) == "1 second"
    assert hs.duration(3, 86400) == "3 days"


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_javascript_gives_the_same_numbers_and_sentences(tmp_path):
    model, start = model_and_start(example_simulator())
    cases = [
        start,
        dict(start, workers=30),
        dict(start, workers=31, bookings=2000),
        dict(start, bookings=0),
        dict(start, send_s=0.5, workers=40, request_ms=2000),
    ]
    script = tmp_path / "check.js"
    script.write_text(
        hs.SIM_CORE
        + f"const m={json.dumps(model)};const cases={json.dumps(cases)};"
        + "console.log(JSON.stringify(cases.map(v=>{const r=simulate(m,v);"
        + "return{jam:r.jam,limit:r.limit,answer:answer(m,r),"
        + "stages:r.stages.map((_,i)=>stageTexts(m,r,i))};})));",
        encoding="utf-8",
    )
    done = subprocess.run(
        [NODE, str(script)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=True,
    )

    for values, found in zip(cases, json.loads(done.stdout)):
        result = hs.simulate(model, values)
        assert found == {
            "jam": result["jam"],
            "limit": result["limit"],
            "answer": hs.answer(model, result),
            "stages": [
                hs.stage_texts(model, result, i) for i in range(len(model["stages"]))
            ],
        }


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------


def test_the_page_shows_the_answer_inputs_and_stages(tmp_path):
    text = built(simulator(), tmp_path)

    assert (
        '<p class="answer" aria-live="polite">The jam is Workers: it gets 180 messages '
        "per minute but can handle 12."
    ) in text
    assert text.count(" disabled>") == 3
    assert 'data-id="bookings" value="180" min="0" max="2000" step="any"' in text
    assert "Starting value 10 s, from the queue board." in text
    assert '<li class="stage jam">' in text
    assert "The queue has room for 1,000 messages and is full after 6 minutes." in text
    assert (
        "Can handle, in messages per minute: Workers × 60 ÷ Time to send one message."
        in text
    )
    assert text.count("const simRun") == 1


def test_the_model_cannot_end_its_script_element(tmp_path):
    text = built(simulator(stages=[dict(STAGE, label="</script><b>x</b>")]), tmp_path)

    assert "</script><b>" not in text
    assert "\\u003c/script>\\u003cb>x\\u003c/b>" in text
    assert "&lt;/script&gt;&lt;b&gt;x&lt;/b&gt;" in text


def test_simulator_words_are_searchable(tmp_path):
    spec = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    bh.write_site(bh.prepare(spec, EXAMPLE.parent, tmp_path))

    assert "where bookings and messages wait" in (tmp_path / "index.html").read_text(
        encoding="utf-8"
    )


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------


def test_the_example_simulator_passes():
    assert problems(example_simulator()) == ([], [])


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"title": ""}, "title: tulis judul simulasi"),
        ({"per": "week"}, "per: tulis second, minute, hour, day"),
        ({"inputs": []}, "inputs: tulis 1 sampai 8 input"),
        ({"inputs": INPUTS * 3}, "inputs: tulis 1 sampai 8 input"),
        ({"inputs": changed(INPUTS, 1, id="Workers")}, "id: pakai huruf kecil"),
        ({"inputs": changed(INPUTS, 1, id="min")}, "selain min dan max"),
        ({"inputs": changed(INPUTS, 1, id="bookings")}, "'bookings' sudah dipakai"),
        ({"inputs": changed(INPUTS, 1, label="")}, "label: tulis nama input"),
        ({"inputs": changed(INPUTS, 1, unit="x" * 31)}, "unit: tulis satuan"),
        ({"inputs": changed(INPUTS, 1, source="")}, "source: tulis asal nilai awal"),
        ({"inputs": changed(INPUTS, 1, value=True)}, "value, min, dan max harus angka"),
        ({"inputs": changed(INPUTS, 1, value=50)}, "dan value di antaranya"),
        ({"inputs": changed(INPUTS, 1, min=2, max=2)}, "min lebih kecil dari max"),
        ({"inputs": changed(INPUTS, 1, step=0)}, "step: tulis angka lebih dari 0"),
        ({"arrivals": "orders"}, "arrivals: tulis id input"),
        (
            {"inputs": changed(INPUTS, 0, min=-10)},
            "min input bookings tidak boleh kurang",
        ),
        ({"stages": []}, "stages: tulis 1 sampai 8 tahap"),
        ({"stages": [dict(STAGE, unit="")]}, "unit: tulis yang ditangani tahap ini"),
        ({"stages": [dict(STAGE, overflow="")]}, "overflow: tulis apa yang terjadi"),
        (
            {
                "stages": [
                    {key: value for key, value in STAGE.items() if key != "capacity"}
                ]
            },
            "capacity: tulis rumus kapasitas",
        ),
        (
            {"stages": [dict(STAGE, capacity="workers *")]},
            "capacity: rumusnya berhenti",
        ),
        (
            {"stages": [dict(STAGE, capacity="bookings / 2")]},
            "capacity: jangan memakai bookings",
        ),
        (
            {"stages": [dict(STAGE, capacity="(workers - 1) * 60")]},
            "capacity: hasilnya 0 saat workers = 1.",
        ),
        (
            {"stages": [dict(STAGE, factor="2 - workers")]},
            "factor: hasilnya -38 saat workers = 40",
        ),
        (
            {"stages": [dict(STAGE, queue="1 / (send_s - 10)")]},
            "queue: hasilnya no limit",
        ),
    ],
)
def test_simulator_problems_are_named(changes, message):
    errors, _ = problems(simulator(**changes))

    assert any(message in error for error in errors), errors


def test_an_em_dash_in_overflow_warns():
    errors, warnings = problems(
        simulator(stages=[dict(STAGE, overflow="Messages wait \u2014 then they drop.")])
    )

    assert errors == []
    assert any("overflow: ada em dash" in warning for warning in warnings)
