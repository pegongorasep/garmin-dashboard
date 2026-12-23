import XCTest
@testable import AhiCore

// Port of Android `ConnectModelTest.kt` (same cases, same names; tests/test_ios_paridad.py checks it).
// Differences: iOS has no «background» step and never reports which permissions were granted, so the permission cases use the last error.

final class ConnectModelTests: XCTestCase {
    private let av = HkAvailability.available

    func testAvailabilityFromSdkStatus() {
        XCTAssertEqual(HkAvailability.of(healthDataAvailable: true), .available)
        XCTAssertEqual(HkAvailability.of(healthDataAvailable: false), .unavailable)
    }

    func testStepFollowsAvailabilityThenConnectionThenBackground() {
        XCTAssertEqual(ConnectModel.step(availability: .unavailable, connected: true, lastError: nil), .unsupported)
        XCTAssertEqual(ConnectModel.step(availability: av, connected: false, lastError: nil), .intro)
        XCTAssertEqual(ConnectModel.step(availability: av, connected: true, lastError: nil), .connected)
        XCTAssertEqual(ConnectModel.step(availability: av, connected: true, lastError: "io"), .connected)
    }

    func testConnectedWithoutTheExercisePermissionGoesBackToTheIntro() {
        XCTAssertEqual(ConnectModel.step(availability: av, connected: true, lastError: "no_permission"), .permissionDenied)
        XCTAssertEqual(ConnectModel.step(availability: av, connected: true, lastError: "security"), .permissionDenied)
        XCTAssertEqual(ConnectModel.step(availability: av, connected: false, lastError: "no_permission"), .intro)
    }

    /// Twin of Android `connectsWithExerciseSleepOrHrv`: iOS never says what was granted, so it connects whenever the
    /// request ran, whatever was chosen in the sheet (workouts, sleep or HRV sync each on their own).
    func testConnectsWithExerciseSleepOrHrv() {
        XCTAssertTrue(ConnectModel.shouldConnect(requested: true))
        XCTAssertFalse(ConnectModel.shouldConnect(requested: false))
    }

    func testConnectsOnlyWithTheExercisePermission() {
        XCTAssertTrue(ConnectModel.shouldConnect(requested: true))
        XCTAssertFalse(ConnectModel.shouldConnect(requested: false))
    }

    func testTheOfferIsOnceAndOnlyWhenThereIsSomethingToConnect() {
        XCTAssertTrue(ConnectModel.shouldOffer(offered: false, connected: false, availability: .available))
        XCTAssertFalse(ConnectModel.shouldOffer(offered: true, connected: false, availability: .available))
        XCTAssertFalse(ConnectModel.shouldOffer(offered: false, connected: true, availability: .available))
        XCTAssertFalse(ConnectModel.shouldOffer(offered: false, connected: false, availability: .unavailable))
    }

    func testAgoUsesTheRightUnit() {
        let now = ISO8601DateFormatter().date(from: "2026-12-19T12:00:00Z")!
        XCTAssertEqual(ConnectModel.ago(now: now, then: now.addingTimeInterval(-30)), Ago(.now, 0))
        XCTAssertEqual(ConnectModel.ago(now: now, then: now.addingTimeInterval(-15 * 60)), Ago(.minutes, 15))
        XCTAssertEqual(ConnectModel.ago(now: now, then: now.addingTimeInterval(-(5 * 3600 + 120))), Ago(.hours, 5))
        XCTAssertEqual(ConnectModel.ago(now: now, then: now.addingTimeInterval(-(3 * 86400 + 60))), Ago(.days, 3))
        XCTAssertEqual(ConnectModel.ago(now: now, then: now.addingTimeInterval(600)), Ago(.now, 0))   // a clock a bit ahead never shows a negative
    }

    func testErrorCodesBecomePlainKinds() {
        XCTAssertNil(ConnectModel.errorKind(nil))
        XCTAssertNil(ConnectModel.errorKind(" "))
        XCTAssertEqual(ConnectModel.errorKind("no_permission"), .noPermission)
        XCTAssertEqual(ConnectModel.errorKind("hk_unavailable"), .health)
        XCTAssertEqual(ConnectModel.errorKind("red"), .network)
        XCTAssertEqual(ConnectModel.errorKind("io"), .network)
        XCTAssertEqual(ConnectModel.errorKind("sesion"), .session)
        XCTAssertEqual(ConnectModel.errorKind("limite"), .limit)
        XCTAssertEqual(ConnectModel.errorKind("http_503"), .server)
        XCTAssertEqual(ConnectModel.errorKind("http_400_bad"), .rejected)
        XCTAssertEqual(ConnectModel.errorKind("IllegalStateException"), .other)
    }

    func testAppLabels() {
        XCTAssertEqual(ConnectModel.appLabel("com.garmin.android.apps.connectmobile"), "Garmin Connect")
        XCTAssertEqual(ConnectModel.appLabel("com.apple.health.1234-ABCD"), "Apple Health")
        XCTAssertEqual(ConnectModel.appLabel("com.fitbit.FitbitMobile"), "Fitbit")
        XCTAssertEqual(ConnectModel.appLabel("com.example.app"), "com.example.app")
    }

    func testAlertsDialogIsNeverCoveredByTheWatchOffer() {
        // «Permitir» pressed: the system dialog is open: wait.
        XCTAssertFalse(ConnectModel.canOfferWatch(web: true, alertsScreen: false, alertsDialogOpen: true))
        XCTAssertFalse(ConnectModel.canOfferWatch(web: true, alertsScreen: true, alertsDialogOpen: false))
        // Answered (allow/deny): now the offer.
        XCTAssertTrue(ConnectModel.canOfferWatch(web: true, alertsScreen: false, alertsDialogOpen: false))
        XCTAssertFalse(ConnectModel.canOfferWatch(web: false, alertsScreen: false, alertsDialogOpen: false))
    }

    func testOfferFlowQuestionThenConnectThenDone() {
        XCTAssertEqual(ConnectModel.offerScreen(step: .intro, wantsConnect: false), .question)
        XCTAssertEqual(ConnectModel.offerScreen(step: .intro, wantsConnect: true), .steps)
        XCTAssertEqual(ConnectModel.offerScreen(step: .permissionDenied, wantsConnect: true), .steps)
        XCTAssertEqual(ConnectModel.offerScreen(step: .connected, wantsConnect: true), .done)
    }

    func testDeniedPermissionGoesBackToTheQuestion() {
        XCTAssertFalse(ConnectModel.wantsConnectAfter(requested: false, before: true))
        XCTAssertTrue(ConnectModel.wantsConnectAfter(requested: true, before: true))
    }

    func testNoWatchMarksOfferedAndFinishes() {
        let store = FakeStore()
        store.connected = false
        XCTAssertTrue(ConnectModel.noWatch(store: store))
        XCTAssertTrue(store.offered)
        XCTAssertFalse(store.connected)
    }
}
