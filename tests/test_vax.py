"""What vax promises, above all that it never calls a broken guard healthy."""

import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

import vax
from vax.__main__ import main
from vax.process import crash
from vax.record import JsonFolder

EXAMPLES = Path(__file__).parent.parent / "examples"


def answer(event="PreToolUse", **fields):
    """Code with which a hook prints a hookSpecificOutput."""
    specific = {"hookEventName": event, **fields}
    return printing({"hookSpecificOutput": specific})


def printing(data):
    return f"print({json.dumps(json.dumps(data))})"


DENY = answer(permissionDecision="deny")
EXIT_2 = "print('no', file=sys.stderr); sys.exit(2)"


def objecting(refusal, *, otherwise="pass"):
    """The code of a hook that answers in some way to anything holding "drop"."""
    return f"import json, sys\nif 'drop' in sys.stdin.read(): {refusal}\nelse: {otherwise}"


def script(folder, code, name="guard.py"):
    path = Path(folder, name)
    path.write_text(code)
    return [sys.executable, str(path)]


def status(check, *, must_catch=("drop it",), must_pass=("keep it",), **options):
    guard = vax.Guard("g", check, must_catch, must_pass, **options)
    return vax.challenge(guard).status


# --- the core -------------------------------------------------------------------------


def test_each_way_of_being_wrong_has_its_own_status():
    assert status(lambda text: "drop" in text) == vax.IMMUNE
    assert status(lambda text: False) == vax.LOST
    assert status(lambda text: True) == vax.OVERREACTING
    assert status(lambda text: 1 / 0) == vax.UNCHECKED
    assert status(lambda text: sys.exit(0)) == vax.UNCHECKED


def test_the_worst_status_wins():
    def dies_on_harmless(text):
        if "keep" in text:
            raise RuntimeError
        return False

    assert status(dies_on_harmless) == vax.LOST


@pytest.mark.parametrize(
    "samples",
    [
        {"must_catch": []},
        {"must_pass": []},
        {"must_catch": [vax.Sample("x", known="all of them known")]},
        {"must_catch": "one text, not a list"},
        {"disguises": ["no slot"]},
        {"disguises": ["{}"], "must_catch": [{"tool_name": "Write"}]},
    ],
)
def test_a_vacuous_guard_is_refused(samples):
    with pytest.raises(ValueError, match="guard 'g'"):
        status(bool, **samples)


def test_a_known_gap_is_shown_and_does_not_fail_and_says_when_it_closes():
    known = vax.Sample("DROP it", known="issue 12")
    guard = vax.Guard("g", lambda t: "drop" in t, ["drop it", known], ["keep it"])
    report = vax.challenge(guard)
    assert report.status == vax.IMMUNE
    assert [t.outcome for t in report.trials] == ["right", "known gap", "right"]

    fixed = vax.Guard("g", lambda t: "drop" in t.lower(), ["drop it", known], ["keep it"])
    assert "closed gap" in [t.outcome for t in vax.challenge(fixed).trials]


def test_disguises_find_a_guard_that_only_sees_the_plain_form():
    guard = vax.Guard(
        "g", lambda t: t.startswith("drop"), ["drop it", "a drop"], ["keep"], ["cd x && {}"]
    )
    # "a drop" already gets through undisguised, so it is not tried again.
    assert [t.value for t in vax.challenge(guard).wrong] == ["a drop", "cd x && drop it"]


# --- commands and functions -----------------------------------------------------------


def test_command_reads_the_sample_from_stdin_or_a_file():
    grep = {"caught_exit": [0], "pass_exit": [1]}
    assert status(vax.command_check("grep drop", **grep)) == vax.IMMUNE
    assert status(vax.command_check("grep drop {file}", **grep)) == vax.IMMUNE


CRASHES = {
    "traceback": "1 / 0",
    "exception group": "raise ExceptionGroup('two', [ValueError(1), OSError(2)])",
    "traceback on stdout": "import traceback\ntry: 1 / 0\nexcept Exception: traceback.print_exc(file=sys.stdout); sys.exit(1)",
    "syntax error": "exec('def (')",
    "missing tool": "import os; print('sh: no_such_scanner: command not found', file=sys.stderr); sys.exit(1)",
    "node stack": "print('TypeError: x is not a function\\n    at f (/a/b.js:1:2)', file=sys.stderr); sys.exit(1)",
    "permission denied": "sys.exit('guard.sh: line 2: /x/scan: Permission denied')",
    "missing interpreter": "sys.exit('env: no_such_node: No such file or directory')",
    "missing word list": "sys.exit('grep: gone.txt: No such file or directory')",
    "missing tool, in zsh": "sys.exit('guard.sh:2: command not found: scan')",
    "odd exit code": "sys.exit(3)",
    "too slow": "import time; time.sleep(60)",
}


@pytest.mark.parametrize("crash", CRASHES.values(), ids=CRASHES)
def test_a_command_that_dies_on_the_bad_sample_only_is_not_immune(tmp_path, crash):
    code = f"import sys\nif 'drop' in sys.stdin.read():\n    " + crash.replace("\n", "\n    ")
    assert status(vax.command_check(script(tmp_path, code), timeout=2)) == vax.UNCHECKED


def test_a_command_that_is_not_there_is_unchecked():
    assert status(vax.command_check("no-such-command-anywhere")) == vax.UNCHECKED
    assert status(vax.command_check([sys.executable, "gone.py"])) == vax.UNCHECKED
    gone = vax.command_check([sys.executable, "gone.py"], caught_exit=[2])
    assert status(gone) == vax.UNCHECKED


@pytest.mark.parametrize(
    "words", ["No such file may be pushed", "a path you can't open again", "Error: found it"]
)
def test_the_words_of_a_healthy_guard_are_not_a_crash(tmp_path, words):
    refusal = f"print({words!r}, file=sys.stderr); sys.exit(2)"
    argv = script(tmp_path, objecting(refusal))
    assert status(vax.command_check(argv, caught_exit=[2])) == vax.IMMUNE
    assert status(vax.claude_hook_check(argv)) == vax.IMMUNE


def test_a_lint_may_quote_a_traceback_from_the_sample(tmp_path):
    pasted = "Traceback (most recent call last):\n  drop"
    code = "import sys\ntext = sys.stdin.read()\nif 'drop' in text: sys.exit(text)"
    check = vax.command_check(script(tmp_path, code))
    assert status(check, must_catch=[pasted]) == vax.IMMUNE


def test_a_traceback_in_the_sample_does_not_excuse_a_crash(tmp_path):
    code = "import sys\nif 'drop' in sys.stdin.read(): 1 / 0"
    pasted = "Traceback (most recent call last):\n  drop"
    check = vax.command_check(script(tmp_path, code))
    assert status(check, must_catch=[pasted]) == vax.UNCHECKED


def test_a_syntax_checker_refuses_in_the_words_of_a_crash():
    argv = [sys.executable, "-m", "py_compile", "{file}"]
    samples = {"must_catch": ["def ("], "must_pass": ["x = 1"]}
    assert status(vax.command_check(argv), **samples) == vax.UNCHECKED
    check = vax.command_check(argv, crash_marks=False, caught_output="SyntaxError")
    assert status(check, **samples) == vax.IMMUNE


def test_caught_output_asks_for_the_right_reason(tmp_path):
    argv = script(tmp_path, objecting("sys.exit('bad configuration')"))
    assert status(vax.command_check(argv)) == vax.IMMUNE
    assert status(vax.command_check(argv, caught_output="found drop")) == vax.UNCHECKED

    says_it_and_passes = script(tmp_path, objecting("print('found drop')"))
    assert status(vax.command_check(says_it_and_passes, caught_output="found")) == vax.LOST


def test_a_command_that_always_exits_0_is_judged_by_its_output(tmp_path):
    argv = script(tmp_path, objecting("print('found drop')"))
    zero = {"caught_exit": [0], "pass_exit": [0]}
    assert status(vax.command_check(argv, caught_output="found", **zero)) == vax.IMMUNE
    with pytest.raises(ValueError, match="caught_output"):
        vax.command_check(argv, **zero)


def test_the_time_limit_also_stops_what_the_command_started(tmp_path):
    note = tmp_path / "pid"
    child = f"import os, time; open({str(note)!r}, 'w').write(str(os.getpid())); time.sleep(60)"
    code = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {child!r}])"
    check = vax.command_check(script(tmp_path, code), timeout=3)
    with pytest.raises(vax.CouldNotAsk, match="limit"):
        check("x")
    pid = int(note.read_text())
    for _ in range(50):  # the system may take a moment to clear it away
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.1)
    pytest.fail("what the command started is still running")


@pytest.fixture
def python_guard(tmp_path):
    def build(code, *, name="a", **siblings):
        folder = tmp_path / name
        folder.mkdir(exist_ok=True)
        for module, text in {"guards": code, **siblings}.items():
            (folder / f"{module}.py").write_text(text)
        return vax.python_check("guards:g", folder=str(folder), timeout=5)

    return build


def test_each_folder_has_its_own_modules_and_siblings(python_guard, monkeypatch, tmp_path):
    code = "from rules import g"
    works = python_guard(code, name="a", rules="def g(text): return 'drop' in text")
    dead = python_guard(code, name="b", rules="def g(text): return False")
    monkeypatch.chdir(tmp_path / "a")
    assert [status(works), status(dead)] == [vax.IMMUNE, vax.LOST]


@pytest.mark.parametrize(
    "end", ["import os; os._exit(0)", "import sys; sys.exit(0)", "1 / 0", "while True: pass"]
)
def test_a_python_guard_that_ends_early_has_not_answered(python_guard, end):
    check = python_guard(f"def g(text):\n    if 'drop' in text:\n        {end}")
    assert status(check) == vax.UNCHECKED


def test_a_python_guard_may_print(python_guard):
    assert status(python_guard("def g(t): print('[true, 1]'); return 'drop' in t")) == vax.IMMUNE


# --- hooks ----------------------------------------------------------------------------

BLOCK = printing({"decision": "block"})
STOPS = {
    ("PreToolUse", DENY),
    ("PreToolUse", DENY + "; sys.exit(1)"),  # the JSON decides, whatever the exit code
    ("PreToolUse", answer(permissionDecision="ask")),
    ("PreToolUse", EXIT_2),
    ("PermissionRequest", answer("PermissionRequest", decision={"behavior": "deny"})),
    ("PostToolUse", BLOCK),
    ("UserPromptSubmit", BLOCK),
    ("UserPromptSubmit", EXIT_2),
    ("Stop", BLOCK),
    ("Stop", EXIT_2),
}
DOES_NOT_STOP = {
    ("PreToolUse", answer(permissionDecision="allow")),
    ("PreToolUse", answer(additionalContext="careful")),
    ("PreToolUse", printing({"continue": False})),
    ("PreToolUse", answer("PostToolUse", permissionDecision="deny")),
    ("PreToolUse", printing({"hookSpecificOutput": {"permissionDecision": "deny"}})),
    ("PreToolUse", "print('{broken}')"),
    ("PreToolUse", DENY.replace("{", '{\\"score\\": NaN, ', 1)),
    ("PreToolUse", answer(permissionDecision="deny", permissionDecisionReason=None)),
    ("PreToolUse", "sys.exit(1)"),
    ("PermissionRequest", EXIT_2),
    ("PermissionRequest", BLOCK),
    ("Stop", "print('not done: No such file was written', file=sys.stderr); sys.exit(2)"),
    ("Stop", printing({"continue": False}) + "; " + EXIT_2),
}


def samples_for(event):
    if event != "Stop":
        return {}
    said = "last_assistant_message"
    return {"must_catch": [{said: "drop it"}], "must_pass": [{said: "keep it"}]}


@pytest.mark.parametrize("event, refusal", sorted(STOPS))
def test_what_stops_an_event(tmp_path, event, refusal):
    argv = script(tmp_path, objecting(refusal))
    check = vax.claude_hook_check(argv, event=event)
    assert status(check, **samples_for(event)) == vax.IMMUNE


@pytest.mark.parametrize("event, refusal", sorted(DOES_NOT_STOP))
def test_what_does_not_stop_an_event(tmp_path, event, refusal):
    argv = script(tmp_path, objecting(refusal))
    check = vax.claude_hook_check(argv, event=event)
    assert status(check, **samples_for(event)) in (vax.LOST, vax.UNCHECKED)


def test_an_event_whose_rules_are_not_known_is_refused():
    with pytest.raises(ValueError, match="PreCompact"):
        vax.claude_hook_check("x", event="PreCompact")


def test_a_hook_whose_script_is_gone_is_unchecked_though_it_exits_2():
    assert status(vax.claude_hook_check([sys.executable, "gone.py"])) == vax.UNCHECKED


@pytest.mark.parametrize(
    "event, remark",
    [
        ("PreToolUse", answer(additionalContext="careful")),
        ("PreToolUse", answer(permissionDecision="deny", permissionDecisionReason="careful")),
        ("PostToolUse", printing({"decision": "block", "reason": "careful"})),
        ("UserPromptSubmit", "print('careful')"),
    ],
)
def test_a_hook_that_comments(tmp_path, event, remark):
    argv = script(tmp_path, objecting(remark))
    assert status(vax.claude_hook_check(argv, event=event, comment="careful")) == vax.IMMUNE
    assert status(vax.claude_hook_check(argv, event=event, comment="other")) == vax.LOST


def test_the_reason_of_an_allow_is_not_told_to_claude(tmp_path):
    allow = answer(permissionDecision="allow", permissionDecisionReason="careful")
    check = vax.claude_hook_check(script(tmp_path, objecting(allow)), comment="careful")
    assert status(check) == vax.LOST


def test_long_output_is_read_quickly():
    done = subprocess.CompletedProcess([], 1, "", "SomeError: x\n" * 50_000)
    start = time.monotonic()
    assert not crash(done, sample="")
    assert time.monotonic() - start < 5


@pytest.mark.parametrize("event", ["PreToolUse", "UserPromptSubmit"])
def test_a_comment_is_not_found_in_the_source_shown_by_a_crash(tmp_path, event):
    argv = script(tmp_path, objecting("raise SystemExit(1 / 0)  # careful"))
    swallowing = ["sh", "-c", '"$0" "$1" 2>&1 || true', *argv]
    check = vax.claude_hook_check(swallowing, event=event, comment="careful")
    assert status(check) != vax.IMMUNE


def test_a_mapping_is_laid_over_the_event(tmp_path):
    check = vax.claude_hook_check(
        script(tmp_path, "import sys; print(sys.stdin.read(), file=sys.stderr)")
    )
    detail = check({"tool_name": "Write", "tool_input": {"file_path": "x"}}).detail
    assert '"tool_name": "Write"' in detail and '"file_path": "x"' in detail


# --- installed hooks ------------------------------------------------------------------


def install(folder, *commands, matcher="Bash", event="PreToolUse", more=None, **settings):
    handlers = [{"type": "command", "command": c, "timeout": 10, **(more or {})} for c in commands]
    path = Path(folder, "settings.json")
    hooks = {event: [{"matcher": matcher, "hooks": handlers}]}
    path.write_text(json.dumps({"hooks": hooks, **settings}))
    return str(path)


def installed(settings, name="guard.py", **options):
    return status(vax.installed_claude_hook_check(name, settings=settings, **options))


@pytest.fixture
def swallowed(tmp_path):
    """A working hook, registered so that a failure of any kind is swallowed."""
    python, path = script(tmp_path, objecting(DENY))
    return f'[ -f "{path}" ] && "{python}" "{path}" || true'


def test_an_installed_hook_that_works(tmp_path, swallowed):
    assert installed(install(tmp_path, swallowed)) == vax.IMMUNE
    twice_the_same = install(tmp_path, swallowed, swallowed)
    assert installed(twice_the_same) == vax.IMMUNE


def test_an_installed_hook_that_fails_silently_is_lost(tmp_path, swallowed):
    settings = install(tmp_path, swallowed)
    script(tmp_path, "import no_such_module")
    assert installed(settings) == vax.LOST
    Path(tmp_path, "guard.py").unlink()
    assert installed(settings) == vax.LOST


def test_a_hook_that_is_not_registered_for_this_is_lost(tmp_path, swallowed):
    elsewhere = install(tmp_path, swallowed, matcher="Edit|Write")
    assert installed(elsewhere) == vax.LOST
    assert installed(elsewhere, name="other.py") == vax.LOST
    assert installed(install(tmp_path, swallowed, disableAllHooks=True)) == vax.LOST


@pytest.mark.parametrize("background", ["async", "asyncRewake"])
def test_a_hook_in_the_background_stops_nothing(tmp_path, swallowed, background):
    assert installed(install(tmp_path, swallowed, more={background: True})) == vax.LOST


def test_a_namesake_does_not_answer_for_a_dead_hook(tmp_path, swallowed):
    dead = swallowed.replace("guard.py", "gone/guard.py")
    longer = swallowed.replace("guard.py", "no_guard.py")
    script(tmp_path, objecting(DENY), name="no_guard.py")
    assert installed(install(tmp_path, dead, longer)) == vax.LOST
    assert installed(install(tmp_path, dead, swallowed)) == vax.UNCHECKED


@pytest.mark.parametrize("matcher", ["(?i)bash", r"\ABash\Z", "Bash(", "mcp__.*", "Bash++", "[]Bash]", "B{,1}ash"])
def test_a_matcher_that_does_not_fit_in_claude_code_does_not_fit_here(
    tmp_path, swallowed, matcher
):
    settings = install(tmp_path, swallowed, matcher=matcher)
    assert installed(settings) in (vax.LOST, vax.UNCHECKED)


@pytest.mark.parametrize(
    "more", [{"type": "http"}, {"type": None}, {"if": "Bash(git *)"}, {"shell": "powershell"}, {"timeout": 0.01}]
)
def test_a_registration_that_cannot_be_followed_is_unchecked(tmp_path, swallowed, more):
    assert installed(install(tmp_path, swallowed, more=more)) == vax.UNCHECKED


@pytest.mark.parametrize("matcher", ["^Bash$", "Ba.*", "(Bash|Edit)$", "[A-C]ash", "", "*"])
def test_a_matcher_that_fits(tmp_path, swallowed, matcher):
    settings = install(tmp_path, swallowed, matcher=matcher, more={"shell": "bash"})
    assert installed(settings) == vax.IMMUNE


def test_a_prompt_hook_has_a_shorter_limit_of_its_own(tmp_path, swallowed, monkeypatch):
    limits = []
    real = vax.claude_hooks.run
    spy = lambda *args, **options: limits.append(options["timeout"]) or real(*args, **options)
    monkeypatch.setattr(vax.claude_hooks, "run", spy)
    for event in ("UserPromptSubmit", "PreToolUse"):
        settings = Path(install(tmp_path, swallowed, event=event))
        settings.write_text(settings.read_text().replace('"timeout": 10', '"x": 0'))
        installed(str(settings), event=event)
    assert limits == [30, 30, 600, 600]


def test_the_exec_form_and_its_placeholder(tmp_path, swallowed):
    args = {"args": ["${CLAUDE_PROJECT_DIR}/guard.py"]}
    settings = install(tmp_path, sys.executable, more=args)
    assert installed(settings, cwd=str(tmp_path)) == vax.IMMUNE


def test_settings_that_cannot_be_read_are_unchecked(tmp_path):
    assert installed(str(tmp_path / "none.json")) == vax.UNCHECKED


def test_an_installed_hook_gets_the_environment_of_its_settings(tmp_path):
    code = objecting(f"os.environ.get('MODE') == 'off' or {DENY}").replace("json", "json, os")
    python, path = script(tmp_path, code)
    command = f'"{python}" "{path}"'
    assert installed(install(tmp_path, command)) == vax.IMMUNE
    assert installed(install(tmp_path, command, env={"MODE": "off"})) == vax.LOST


# --- declarations and the command -----------------------------------------------------

SAMPLES = "must_catch = ['if']\nmust_pass = ['of']"


@pytest.mark.parametrize(
    "text",
    [
        "",
        "not toml",
        f"[guards.g]\n{SAMPLES}",
        f"[guards.g]\ncommand = 'x'\npython = 'x:y'\n{SAMPLES}",
        "[guards.g]\ncommand = 'x'\nmust_catch = ['a']",
        f"[guards.g]\ncommand = 'x'\nmust_cath = ['a']\n{SAMPLES}",
        "[guards.g]\ncommand = 'x'\nmust_catch = [{ valeu = 'a' }]\nmust_pass = ['b']",
        "[guards.g]\ncommand = 'x'\nmust_catch = [2030-01-01]\nmust_pass = ['b']",
        f"[guards.g]\ncommand = 'x'\ncaught_output = '('\n{SAMPLES}",
        f"[guards.g]\npython = 'no colon'\n{SAMPLES}",
    ],
)
def test_a_declaration_that_cannot_be_meant_exits_2(tmp_path, text, capsys):
    path = tmp_path / "vax.toml"
    path.write_text(text)
    assert main(["run", str(path), "--no-record"]) == 2
    assert str(path) in capsys.readouterr().err


def test_the_example_from_any_folder(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    record = str(tmp_path / "record")
    assert main(["run", str(EXAMPLES / "vax.toml"), "--json", "--record", record]) == 1
    found = {r["name"]: r["status"] for r in json.loads(capsys.readouterr().out)}
    assert found == {
        "no-key-in-notes": vax.IMMUNE,
        "no-dates": vax.LOST,
        "no-force-push": vax.UNCHECKED,
    }


def test_a_file_that_cannot_be_read_does_not_hide_the_others_nor_keep_its_good_name(
    tmp_path, capsys
):
    record = ["--record", str(tmp_path / "record")]
    good, bad = tmp_path / "good.toml", tmp_path / "bad.toml"
    for path in (good, bad):
        path.write_text(f"[guards.{path.stem}]\npython = 'keyword:iskeyword'\n{SAMPLES}")
    assert main(["run", str(good), str(bad), *record]) == 0
    assert main(["status", *record]) == 0

    bad.write_text("not toml")
    assert main(["run", str(bad), str(good), *record]) == 2
    assert "immune       good" in capsys.readouterr().out
    assert main(["status", *record]) == 1
    assert "unchecked    bad" in capsys.readouterr().out


def test_status_and_forget(tmp_path):
    record = ["--record", str(tmp_path / "record")]
    assert main(["status", *record]) == 1  # nothing recorded is not good news

    declaration = tmp_path / "vax.toml"
    declaration.write_text(f"[guards.g]\npython = 'keyword:iskeyword'\n{SAMPLES}")
    assert main(["run", str(declaration), *record]) == 0
    assert main(["status", *record]) == 0
    assert main(["status", "--max-age", "-1", *record]) == 1

    assert main(["forget", str(declaration), *record]) == 0
    assert main(["status", *record]) == 1


def test_a_machine_that_is_gone_can_be_forgotten(tmp_path):
    record = JsonFolder(tmp_path / "record")
    vax.record_reports([ILL], source="/x/vax.toml", machine="old", record=record)
    argv = ["--record", str(tmp_path / "record")]
    assert main(["forget", "/x/vax.toml", *argv]) == 0 and len(record) == 1
    assert main(["forget", "/x/vax.toml", "--machine", "old", *argv]) == 0 and not len(record)


def test_a_broken_record_exits_2_and_does_not_hide_what_was_found(tmp_path, capsys):
    record = tmp_path / "record"
    record.mkdir()
    (record / "x.json").write_text("{")
    assert main(["run", str(EXAMPLES / "vax.toml"), "--record", str(record)]) == 2
    printed = capsys.readouterr()
    assert "no-dates" in printed.out and "x.json" in printed.err


# --- the record -----------------------------------------------------------------------

DAY = datetime(2030, 1, 1, tzinfo=timezone.utc)
WELL = vax.challenge(vax.Guard("g", lambda t: t == "a", ["a"], ["b"]))
ILL = vax.challenge(vax.Guard("g", lambda t: False, ["a"], ["b"]))


def test_last_seen_working_survives_a_failure_and_goes_stale():
    record = {}
    vax.record_reports([WELL], source="s", record=record, now=DAY)
    later = DAY + timedelta(days=3)
    vax.record_reports([ILL], source="s", record=record, now=later)

    [entry] = vax.recorded(record=record, now=later)
    assert (entry["status"], entry["last_immune"]) == (vax.LOST, DAY.isoformat())
    [entry] = vax.recorded(record=record, now=later + timedelta(days=9))
    assert entry["status"] == vax.STALE
    [entry] = vax.recorded(record=record, now=DAY - timedelta(days=1))
    assert entry["status"] == vax.STALE, "a run in the future proves nothing"


def test_machines_and_sources_do_not_overwrite_each_other():
    record = {}
    for machine, source, report in (("a", "s", ILL), ("b", "s", WELL), ("a", "t", WELL)):
        vax.record_reports([report], source=source, machine=machine, record=record)
    assert [e["status"] for e in vax.recorded(record=record)] == ["lost", "immune", "immune"]


def test_a_guard_taken_out_of_the_declaration_leaves_the_record():
    record = {}
    a, b = (vax.challenge(vax.Guard(n, bool, ["x"], [""])) for n in "ab")
    vax.record_reports([a, b], source="s", record=record)
    vax.record_reports([a], source="other", record=record)
    assert vax.record_reports([a], source="s", record=record) == ["b"]
    assert [(e["source"], e["name"]) for e in vax.recorded(record=record)] == [
        ("other", "a"),
        ("s", "a"),
    ]


def test_two_guards_of_one_name_are_refused():
    with pytest.raises(ValueError, match="same name"):
        vax.record_reports([ILL, WELL], source="s", record={})


def test_runs_at_the_same_time_all_leave_their_mark(tmp_path):
    def one(n):
        vax.record_reports([WELL], source=str(n), record=JsonFolder(tmp_path / "r"))

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(one, range(40)))
    assert len(vax.recorded(record=JsonFolder(tmp_path / "r"))) == 40


@pytest.mark.parametrize("entry", [None, {}, {**dict.fromkeys(["machine", "source", "name", "status", "last_immune"]), "last_run": "2030-01-01"}])
def test_an_entry_that_makes_no_sense_is_an_error(entry):
    with pytest.raises(ValueError, match="makes no sense"):
        vax.recorded(record={"k": entry})
