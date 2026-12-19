"""Parity guard: every Android `sources` unit test has an iOS twin with the same cases (docs/PLAN_FUENTES.md F6a, docs/PLAN_IOS.md).

`SourcesTest.kt` -> `SourcesTests.swift`, and each `@Test fun fooBar` -> `func testFooBar`. An iOS file may have extra cases."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ANDROID = ROOT / "apps" / "android" / "app" / "src" / "test" / "java" / "com" / "ahilallevas" / "app" / "sources"
IOS = ROOT / "apps" / "ios" / "AhiCore" / "Tests" / "AhiCoreTests"
# Android tests of screens that iOS has not built yet (the connect screen comes after F4b/F6b); remove from here when ported.
PENDING = {"ConnectModelTest", "DataRefreshTest"}   # DataRefreshTest: the iOS web view refresh comes with F6b


def _cases(kotlin: str) -> list[str]:
    return re.findall(r"@Test\s+fun\s+(\w+)\s*\(", kotlin)


def test_every_android_sources_test_has_an_ios_twin():
    checked = 0
    for kt in sorted(ANDROID.glob("*Test.kt")):
        if kt.stem in PENDING:
            continue
        twin = IOS / f"{kt.stem}s.swift"
        assert twin.exists(), f"{kt.name}: missing iOS twin {twin.name}"
        swift = twin.read_text(encoding="utf-8")
        cases = _cases(kt.read_text(encoding="utf-8"))
        assert cases, kt.name
        for name in cases:
            fn = "test" + name[0].upper() + name[1:]
            assert re.search(rf"func\s+{fn}\s*\(", swift), f"{twin.name}: missing case `{fn}` (Android `{name}`)"
        checked += 1
    assert checked >= 2
