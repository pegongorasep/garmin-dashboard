"""Parity guard: every Android `sources` and `outing` unit test has an iOS twin with the same cases (docs/PLAN_FUENTES.md F6a,
docs/PLAN_IOS.md iOS-3).

`SourcesTest.kt` -> `SourcesTests.swift`, and each `@Test fun fooBar` -> `func testFooBar`. An iOS file may have extra cases.
The outing engine is checked by the same shared fixtures (apps/shared/gps_fixtures) on both sides, plus the ported unit tests
of `outing/`; the other outing tests (formats, state, folder, contract, monito rules, route colors) have iOS twins with
renamed cases in `OutingSupportTests.swift`, listed in `RENAMED` (the Android names are Spanish)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ANDROID = ROOT / "apps" / "android" / "app" / "src" / "test" / "java" / "com" / "ahilallevas" / "app" / "sources"
IOS = ROOT / "apps" / "ios" / "AhiCore" / "Tests" / "AhiCoreTests"
# Android tests that iOS does not mirror yet (none: the connect screen and the web view refresh landed in F6b).
PENDING: set[str] = set()
# Android only, for good: it reports which permissions were granted, which HealthKit never tells.
ANDROID_ONLY = {"PermissionReportTest"}
# Sleep and HRV (docs/PLAN_SUENO.md) were ported with each platform's own model, so a case can have another name on iOS
# (value) or no twin at all (None): Health Connect says which permissions were granted and HealthKit never does.
SLEEP_TWINS: dict[str, str | None] = {
    "eachGroupAsksOnlyForWhatItMisses": None,
    "anUnchangedPermissionResultOpensHealthConnect": None,
    "stagesMapToTheContractNames": "testHealthKitValuesMapToServerNames",
    "aSessionWithoutStagesIsOneSleptInterval": None,   # HealthKit has no sessions, only stage samples
    "windowIsThirtyDaysThenThree": "testThirtyDaysUntilOneUploadGotThroughThenThree",
    "bodyFollowsTheContractAndIsNullWhenEmpty": "testBodyFollowsTheContract",
    "overTheLimitTheWindowStartsAtTheFirstEntrySent": "testOverTheLimitKeepsTheNewestAndMovesTheWindow",
    "sleepWorksWithoutTheExercisePermission": None,
    "nothingUsefulGrantedIsNoPermission": None,
    "workoutsWorkWithoutSleepAndSleepKindsStayOutOfTheToken": None,
    "firstUploadReadsThirtyDaysThenThreeAndAnEqualOneIsNoChange": "testThirtyDaysUntilOneUploadGotThroughThenThree",
    "aNewlyGrantedPermissionReadsThirtyDaysAgain": None,
    "aFailedSleepUploadKeepsTheLongWindowAndDoesNotStopWorkouts": "testThirtyDaysUntilOneUploadGotThroughThenThree",
    "aReadErrorIsRecordedAndNothingIsSent": "testATypeNeverAskedAboutIsEmptyButALockedPhoneSendsNothing",
    "noDataMeansNoRequest": "testNothingToSendMakesNoRequest",
    "theDiagnosticSaysWhatArrivedAndIsSentOnlyWhenItChanges": "testDiagnosticIsShortAndReadsHealthOnce",
    "otherAccountOnTheSleepUploadDisconnects": "testAKeyOfAnotherAccountDisconnects",
    "sleepGoesToItsOwnPathWithTheSameKey": "testUploadGoesToTheSleepEndpointWithTheKey",
}
OUTING = ANDROID.parent / "outing"


def _cases(kotlin: str) -> list[str]:
    return re.findall(r"@Test\s+fun\s+(\w+)\s*\(", kotlin)


def test_every_android_sources_test_has_an_ios_twin():
    checked = 0
    for kt in sorted(ANDROID.glob("*Test.kt")):
        if kt.stem in PENDING or kt.stem in ANDROID_ONLY:
            continue
        twin = IOS / f"{kt.stem}s.swift"
        assert twin.exists(), f"{kt.name}: missing iOS twin {twin.name}"
        swift = twin.read_text(encoding="utf-8")
        cases = _cases(kt.read_text(encoding="utf-8"))
        assert cases, kt.name
        sleep = (IOS / "SleepSyncTests.swift").read_text(encoding="utf-8")
        for name in cases:
            if name in SLEEP_TWINS:
                twin_name = SLEEP_TWINS[name]
                assert twin_name is None or re.search(rf"func\s+{twin_name}\s*\(", sleep), f"SleepSyncTests.swift: missing `{twin_name}`"
                continue
            fn = "test" + name[0].upper() + name[1:]
            assert re.search(rf"func\s+{fn}\s*\(", swift), f"{twin.name}: missing case `{fn}` (Android `{name}`)"
        checked += 1
    assert checked >= 2


def test_every_android_outing_engine_test_has_an_ios_twin():
    checked = 0
    for kt in sorted(OUTING.glob("*Test.kt")):
        twin = IOS / f"{kt.stem}s.swift"
        assert twin.exists(), f"{kt.name}: missing iOS twin {twin.name}"
        swift = twin.read_text(encoding="utf-8")
        cases = _cases(kt.read_text(encoding="utf-8"))
        assert cases, kt.name
        sleep = (IOS / "SleepSyncTests.swift").read_text(encoding="utf-8")
        for name in cases:
            if name in SLEEP_TWINS:
                twin_name = SLEEP_TWINS[name]
                assert twin_name is None or re.search(rf"func\s+{twin_name}\s*\(", sleep), f"SleepSyncTests.swift: missing `{twin_name}`"
                continue
            fn = "test" + name[0].upper() + name[1:]
            assert re.search(rf"func\s+{fn}\s*\(", swift), f"{twin.name}: missing case `{fn}` (Android `{name}`)"
        checked += 1
    assert checked == 3


# Android tests outside `sources/` and `outing/` whose iOS twin lives in OutingSupportTests.swift with English names.
RENAMED = {
    "FormatoSalidaTest.kt": ["OutingFormatTests"],
    "EstadoSalidaTest.kt": ["OutingStateTests"],
    "CarpetaSalidaTest.kt": ["OutingStateTests"],
    "MonitoLocalTest.kt": ["MonitoRulesTests"],
    "MapaSalidaTest.kt": ["OutingMapTests"],
}


def test_renamed_outing_tests_have_a_twin_class_with_at_least_as_many_cases():
    support = (IOS / "OutingSupportTests.swift").read_text(encoding="utf-8")
    for kt_name, classes in RENAMED.items():
        kt = (ANDROID.parent / kt_name).read_text(encoding="utf-8")
        for cls in classes:
            assert re.search(rf"final class {cls}\b", support), f"{kt_name}: missing {cls}"
        # MapaSalidaTest also covers the scale bar, which iOS does not have (MapKit draws its own).
        expected = len(_cases(kt)) - (1 if kt_name == "MapaSalidaTest.kt" else 0)
        found = sum(len(re.findall(r"func test\w+\(", support[support.index(f"final class {c}"):].split("\nfinal class ")[0])) for c in classes)
        assert found >= expected, kt_name
