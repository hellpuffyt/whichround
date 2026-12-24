import json
import os
import re
import shlex
import subprocess
import sys

import pytest

from whichround.cli import main, report
from whichround.invoice import InputError, parse


def invoice(**changes):
    line = {"quantity": 3, "unit_price": "1.15", "tax_rate": 20, **changes.pop("line", {})}
    return {"prices_include_tax": False, "lines": [line], "printed": {"net": "3.45"}, **changes}


def text(*invoices, **top):
    return json.dumps({"invoices": list(invoices), **top})


@pytest.mark.parametrize(
    "name, code, status", [("one", 0, "one"), ("none", 1, "none"), ("several", 3, "several")]
)
def test_exit_codes_and_json(request, capsys, name, code, status):
    path = str(request.config.rootpath / f"examples/{name}.json")
    assert main([path]) == code
    assert capsys.readouterr().out
    assert main([path, "--json"]) == code
    data = json.loads(capsys.readouterr().out)
    assert data["status"] == status
    assert (len(data["candidates"]) == 1) == (status == "one")
    assert ("suggestion" in data) == (status == "several")
    assert ("no_fit" in data) == (status == "none")


def test_suggested_invoice_can_be_fed_back(request, tmp_path, capsys):
    source = json.loads((request.config.rootpath / "examples/several.json").read_text())
    main([str(request.config.rootpath / "examples/several.json"), "--json"])
    data = json.loads(capsys.readouterr().out)
    before = {rule["id"] for rule in data["candidates"]}
    for outcome in data["suggestion"]["outcomes"]:
        figures = {key: outcome[key] for key in ("net", "tax", "total")}
        added = {"id": "next", **data["suggestion"]["invoice"], "printed": figures}
        path = tmp_path / "next.json"
        path.write_text(json.dumps({"invoices": [*source["invoices"], added]}))
        main([str(path), "--json"])
        left = {rule["id"] for rule in json.loads(capsys.readouterr().out)["candidates"]}
        assert left == set(outcome["candidates"]) < before


@pytest.mark.parametrize(
    "figure, first, missing",
    [("total", "3.45", ["net", "tax"]), ("tax", "0.57", ["net", "total"])],
)
def test_one_printed_figure_and_tax_in_the_prices(figure, first, missing):
    """Following the suggestions always makes progress, and ends by naming what is missing."""
    # Its tax per unit is the same whether or not the line is rounded, so the tax alone cannot tell.
    truth = "tax:unit/half_up amounts:line/half_up"
    given = [invoice(prices_include_tax=True, printed={figure: first})]
    counts, texts = [], []
    while True:
        data, lines = report(parse(text(*given)))
        texts.append("\n".join(lines))
        counts.append(len(data["candidates"]))
        assert counts == sorted(set(counts), reverse=True)  # Otherwise this would go on for ever.
        assert truth in [rule["id"] for rule in data["candidates"]]
        if not data["suggestion"]:
            break
        outcomes = data["suggestion"]["outcomes"]
        [true] = {outcome[figure] for outcome in outcomes if truth in outcome["candidates"]}
        given.append({**data["suggestion"]["invoice"], "printed": {figure: true}})
    assert f"Then add the {figure} it prints to your file. The rules left would be:" in texts[0]
    assert data["search"]["missing_figures"] == missing
    assert f"No invoice that separates them by the printed {figure} was found" in texts[-1]
    assert f"The {missing[0]} or the {missing[1]} could" in texts[-1]


def test_one_rule_is_one_of_the_list(request, capsys):
    path = str(request.config.rootpath / "examples/one.json")
    main([path])
    assert "Other rules, outside this list, can give the same totals." in capsys.readouterr().out
    main([path, "--json"])
    assert "outside this list" in json.loads(capsys.readouterr().out)["note"]


def test_readme_shows_real_output(request, capsys, monkeypatch):
    monkeypatch.chdir(request.config.rootpath)
    readme = (request.config.rootpath / "README.md").read_text(encoding="utf-8")
    shown = re.findall(r"```sh\n(whichround examples/[^\n]+)\n```\n+```text\n(.*?)```", readme, re.S)
    assert len(shown) == 3
    for command, output in shown:
        main(shlex.split(command)[1:])
        assert capsys.readouterr().out == output


def test_no_fit_names_a_wrong_sum(tmp_path, capsys):
    path = tmp_path / "wrong.json"
    path.write_text(
        text(invoice(printed={"net": "3.45", "tax": "0.69", "total": "4.15"}), invoice(), invoice())
    )
    assert main([str(path)]) == 1
    out = capsys.readouterr().out
    assert "Invoice 1: printed net 3.45 + tax 0.69 is not the printed total 4.15." in out
    assert "Not reproduced by any rule, even alone: 1" in out
    assert "Every known rule reproduces the other 2." in out


@pytest.mark.parametrize(
    "content, message",
    [
        ("{", "not valid JSON"),
        ("[]", "expected an object"),
        ("{}", "missing invoices"),
        ('{"invoices": []}', "1 to 1000 entries"),
        ('{"invoices": [], "invoices": []}', "same key twice"),
        (text(invoice(), currency_decimals=9), "currency_decimals"),
        (text(invoice(line={"quantity": -1})), "not negative"),
        (text(invoice(line={"quantity": 0})), "above zero"),
        (text(invoice(line={"quantity": "1e3"})), "plain number"),
        (text(invoice(line={"quantity": "1/3"})), "plain number"),
        (text(invoice(line={"quantity": True})), "plain number"),
        (text(invoice(line={"quantity": "\u0663"})), "plain number"),
        ('{"invoices": [{"lines": NaN}]}', "NaN"),
        (text(invoice(line={"tax_rate": 101})), "above 100"),
        (text(invoice(line={"discount": 4})), "larger than the line"),
        (text(invoice(line={"discount_pct": 4})), "unknown key discount_pct"),
        (text(invoice(line={"\u001b[2J": 4})), r"unknown key \x1b[2J"),
        (text(invoice(printed={})), "at least one of"),
        (text(invoice(printed={"net": "3.455"})), "more than 2 decimals"),
        (text(invoice(prices_include_tax="no")), "true or false"),
        (text(invoice(id="x"), invoice(id="x")), "same id"),
        (text(invoice(id="\u001b[2J")), "printable"),
        # the id keeps the test name short enough for an environment variable on Windows
        pytest.param("[" * 200_000, "not valid JSON", id="deep"),
    ],
)
def test_bad_input_is_refused(tmp_path, capsys, content, message):
    path = tmp_path / "bad.json"
    path.write_text(content, encoding="utf-8")
    assert main([str(path)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert message in captured.err


def test_unreadable_files_exit_with_2(tmp_path, capsys):
    assert main([str(tmp_path / "missing.json")]) == 2
    (tmp_path / "latin.json").write_bytes(b"\xff\xfe")
    assert main([str(tmp_path / "latin.json")]) == 2
    with pytest.raises(SystemExit) as stopped:
        main([])
    assert stopped.value.code == 2


@pytest.mark.parametrize(
    "arguments, closed", [(["examples/one.json"], "stdout"), (["--rules"], "stdout"), (["-"], "stdin")]
)
def test_a_closed_stream_ends_with_a_plain_message(request, capsys, monkeypatch, arguments, closed):
    monkeypatch.chdir(request.config.rootpath)
    monkeypatch.setattr(sys, closed, None)
    assert main(arguments) == 2
    assert capsys.readouterr().err == "whichround: standard input or output is closed\n"


@pytest.mark.parametrize(
    "arguments, code",
    [
        (["examples/one.json"], 0),
        (["examples/none.json"], 1),
        (["--rules"], 0),
        (["--help"], 0),
        (["--version"], 0),
    ],
)
def test_a_reader_that_leaves_early_changes_nothing(request, arguments, code):
    reader, writer = os.pipe()
    os.close(reader)
    command = [sys.executable, "-m", "whichround", *arguments]
    done = subprocess.run(command, cwd=request.config.rootpath, stdout=writer, stderr=subprocess.PIPE)
    os.close(writer)
    assert (done.returncode, done.stderr) == (code, b"")


@pytest.mark.parametrize("arguments", [["examples/one.json"], ["--help"]])
def test_an_answer_that_cannot_be_written_ends_with_2(request, arguments):
    command = [sys.executable, "-m", "whichround", *arguments]
    with open(os.devnull, "rb") as only_for_reading:
        done = subprocess.run(
            command, cwd=request.config.rootpath, stdout=only_for_reading, stderr=subprocess.PIPE
        )
    assert done.returncode == 2
    assert done.stderr.startswith(b"whichround: cannot write the answer: ")
    assert done.stderr.count(b"\n") == 1


def test_a_crash_is_not_mistaken_for_no_rule_fits(request, capsys, monkeypatch):
    monkeypatch.setattr("whichround.cli.report", lambda _: 1 / 0)
    assert main([str(request.config.rootpath / "examples/one.json")]) == 2
    assert "ZeroDivisionError" in capsys.readouterr().err


def test_a_terminal_without_unicode_still_gets_an_answer(tmp_path):
    path = tmp_path / "name.json"
    path.write_text(text(invoice(id="N\u00e9-\u0967")), encoding="utf-8")
    environment = {**os.environ, "PYTHONIOENCODING": "ascii"}
    command = [sys.executable, "-m", "whichround", str(path)]
    assert subprocess.run(command, env=environment, capture_output=True).returncode == 3


def test_invoices_without_tax_get_a_suggestion(tmp_path, capsys):
    path = tmp_path / "zero.json"
    path.write_text(text(invoice(line={"tax_rate": 0})))
    assert main([str(path), "--json"]) == 3
    assert json.loads(capsys.readouterr().out)["suggestion"]["adds"] == ["a discount"]


def test_too_many_lines_are_refused():
    many = invoice(lines=[invoice()["lines"][0]] * 1000)
    with pytest.raises(InputError, match="20000 lines"):
        parse(text(*[many] * 21))


def test_numbers_keep_every_digit():
    # As a binary float this would be 0.1000000000000000055...
    [observation] = parse(
        '{"invoices": [' + json.dumps(invoice(line={"unit_price": 0})).replace(": 0", ": 0.1") + "]}"
    )
    [line] = observation.invoice.lines
    assert (line.unit_price.numerator, line.unit_price.denominator) == (1, 10)


def test_source_uses_no_floats(request):
    for path in (request.config.rootpath / "src").rglob("*.py"):
        code = path.read_text(encoding="utf-8")
        assert not re.search(r"\bfloat\(|import math|: float|-> float", code), path
