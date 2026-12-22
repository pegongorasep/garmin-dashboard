"""Lock on long JS lines (docs/PLAN_JS_LEGIBLE.md, phase J1): per `site/*.js` file, the number of lines longer than
MAX_LINE must equal the baseline in `js_estilo_base.json`. It can only go down, and the baseline goes down with it.
Rewrite the baseline with `python tests/test_js_estilo.py`."""
import json
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
BASELINE = ROOT / "tests" / "js_estilo_base.json"
MAX_LINE = 140
# Drawing catalogs (data, not logic) and the generated icons.
EXCEPTIONS = ("viaje_dibujos.js", "vestuario.js", "escenas_*.js", "iconos.js", "corredor.js")
REWRITE = "python tests/test_js_estilo.py"


def count_long_lines():
    """{file name: lines over MAX_LINE}, only for files that have at least one."""
    counts = {}
    for path in sorted(SITE.glob("*.js")):
        if any(fnmatch(path.name, pattern) for pattern in EXCEPTIONS):
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        long_lines = sum(1 for line in lines if len(line) > MAX_LINE)
        if long_lines:
            counts[path.name] = long_lines
    return counts


def compare(counts, baseline):
    """One message per file whose count differs from the baseline."""
    problems = []
    for name in sorted(counts.keys() | baseline.keys()):
        actual = counts.get(name, 0)
        allowed = baseline.get(name, 0)
        if actual > allowed:
            problems.append(f"site/{name}: {actual} lines over {MAX_LINE} characters (baseline {allowed}); split the new ones")
        elif actual < allowed:
            problems.append(f"site/{name}: baseline {allowed} but only {actual} long lines; lower it with `{REWRITE}`")
    return problems


def test_long_lines_match_baseline():
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    problems = compare(count_long_lines(), baseline)
    assert not problems, "\n".join(problems)


def test_compare_reports_growth_new_file_and_stale_baseline():
    problems = compare({"a.js": 3, "new.js": 1, "same.js": 2}, {"a.js": 2, "gone.js": 1, "same.js": 2})
    assert [problem.split(":")[0] for problem in problems] == ["site/a.js", "site/gone.js", "site/new.js"]
    assert REWRITE in problems[1]


if __name__ == "__main__":
    BASELINE.write_text(json.dumps(count_long_lines(), indent=2) + "\n", encoding="utf-8")
