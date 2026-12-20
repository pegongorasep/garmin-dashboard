import XCTest
@testable import AhiCore

/// Twin of Android `outing/OutingEngineTest` (same cases, same numbers).
final class OutingEngineTests: XCTestCase {
    // 0.0001 degree of latitude = about 11.12 m
    private func fix(_ tMs: Int64, _ lat: Double, lon: Double = -99.0, accuracy: Double = 5.0) -> Fix {
        Fix(tMs: tMs, lat: lat, lon: lon, accuracyM: accuracy, altM: nil)
    }

    /// A route going north at `speed` m/s, one fix per second; each fix reaches the app when it is taken.
    private func addRoute(_ engine: OutingEngine, _ speed: Double, _ seconds: Int, fromMs: Int64 = 0, lat0: Double = 19.0) {
        for s in 0...seconds {
            let t = fromMs + Int64(s) * 1000
            engine.add(fix(t, lat0 + speed * Double(s) / 111_195.0), receivedMs: t)
        }
    }

    @discardableResult
    private func addAt(_ engine: OutingEngine, _ f: Fix) -> Bool { engine.add(f, receivedMs: f.tMs) }

    func testHaversineKnownDistance() {
        XCTAssertEqual(Geo.distanceM(19.0, -99.0, 19.01, -99.0), 1112.0, accuracy: 5.0)
    }

    func testDistanceOfASyntheticRoute() {
        let engine = OutingEngine()
        addRoute(engine, 3.0, 100)
        XCTAssertEqual(engine.distanceM, 300.0, accuracy: 6.0)
    }

    func testIgnoresBadAccuracy() {
        let engine = OutingEngine()
        addAt(engine, fix(0, 19.0))
        XCTAssertFalse(addAt(engine, fix(1000, 19.001, accuracy: 25.0)))
        XCTAssertEqual(engine.distanceM, 0.0, accuracy: 0.0)
        XCTAssertTrue(addAt(engine, fix(2000, 19.00005)))
        XCTAssertEqual(engine.distanceM, 5.6, accuracy: 0.5)
    }

    func testAccuracyAbove20IsDroppedAndExactly20Counts() {
        let engine = OutingEngine()
        addAt(engine, fix(0, 19.0))
        XCTAssertFalse(addAt(engine, fix(5_000, 19.001, accuracy: 21.0)))
        XCTAssertTrue(addAt(engine, fix(10_000, 19.001, accuracy: 20.0)))
    }

    func testIgnoresImpossibleJumps() {
        let engine = OutingEngine()
        addAt(engine, fix(0, 19.0))
        XCTAssertFalse(addAt(engine, fix(1000, 19.01)))
        XCTAssertEqual(engine.distanceM, 0.0, accuracy: 0.0)
        XCTAssertTrue(addAt(engine, fix(2000, 19.00006)))
    }

    func testIgnoresTimeThatDoesNotAdvance() {
        let engine = OutingEngine()
        addAt(engine, fix(1000, 19.0))
        XCTAssertFalse(addAt(engine, fix(1000, 19.00001)))
        XCTAssertFalse(addAt(engine, fix(500, 19.00001)))
    }

    func testAFixFiveMetersAwayDoesNotCount() {
        let engine = OutingEngine()
        addAt(engine, fix(0, 19.0))
        XCTAssertFalse(addAt(engine, fix(5_000, 19.00003)))
        XCTAssertTrue(addAt(engine, fix(8_000, 19.00008)))
        XCTAssertEqual(engine.countedFixes().count, 2)
    }

    func testSlowDriftIsStandingStill() {
        let engine = OutingEngine()
        addAt(engine, fix(0, 19.0))
        XCTAssertFalse(addAt(engine, fix(20_000, 19.00006)))
    }

    func testStandingStillAddsNothing() {
        let engine = OutingEngine()
        addRoute(engine, 3.0, 10)
        let distance = engine.distanceM
        let count = engine.countedFixes().count
        for s in 1...300 { addAt(engine, fix(10_000 + Int64(s) * 1000, 19.0 + 30.0 / 111_195.0 + Double(s % 2) * 0.00001)) }
        XCTAssertEqual(engine.distanceM, distance, accuracy: 0.0)
        XCTAssertEqual(engine.countedFixes().count, count)
    }

    func testMovingTimeAndSplits() {
        let engine = OutingEngine()
        addRoute(engine, 3.0, 400)
        XCTAssertEqual(Double(engine.movingMs), 400_000.0, accuracy: 3_000.0)
        let snapshot = engine.snapshot(400_000)
        XCTAssertEqual(snapshot.splits.count, 1)
        XCTAssertEqual(Double(snapshot.splits[0].ms), 333_000.0, accuracy: 6_000.0)
        XCTAssertEqual(snapshot.avgPaceSKm!, 333.0, accuracy: 8.0)
    }

    func testStandingStillAddsNoMovingTime() {
        let engine = OutingEngine()
        addRoute(engine, 3.0, 20)
        let before = engine.movingMs
        for s in 21...80 { addAt(engine, fix(Int64(s) * 1000, 19.0 + 60.0 / 111_195.0)) }
        XCTAssertEqual(Double(engine.movingMs), Double(before), accuracy: 12_000.0)
    }

    func testSplitCrossingIsInterpolated() {
        let tracker = SplitTracker()
        XCTAssertNil(tracker.register(distanceM: 0.0, movingMs: 0))
        XCTAssertNil(tracker.register(distanceM: 990.0, movingMs: 330_000))
        let first = tracker.register(distanceM: 1010.0, movingMs: 336_000)!
        XCTAssertEqual(first.number, 1)
        XCTAssertEqual(Double(first.ms), 333_000.0, accuracy: 50.0)
        let second = tracker.register(distanceM: 2005.0, movingMs: 666_000)!
        XCTAssertEqual(second.number, 2)
        XCTAssertTrue((320_000...340_000).contains(second.ms))
    }

    func testOneFixCanCompleteSeveralSplits() {
        let tracker = SplitTracker()
        tracker.register(distanceM: 0.0, movingMs: 0)
        XCTAssertEqual(tracker.register(distanceM: 3100.0, movingMs: 1_000_000)!.number, 3)
        XCTAssertEqual(tracker.count, 3)
    }

    func testAveragePaceNeedsDistanceAndTime() {
        let engine = OutingEngine()
        XCTAssertNil(engine.avgPaceSKm())
        addRoute(engine, 3.0, 60)
        XCTAssertEqual(engine.avgPaceSKm()!, 333.0, accuracy: 10.0)
    }

    func testCurrentPaceWalking() {
        let engine = OutingEngine()
        addRoute(engine, 1.4, 60)
        XCTAssertEqual(engine.snapshot(60_000).currentPaceSKm!, 714.0, accuracy: 15.0)
    }

    func testCurrentPaceRunning() {
        let engine = OutingEngine()
        addRoute(engine, 3.0, 60)
        XCTAssertEqual(engine.snapshot(60_000).currentPaceSKm!, 333.0, accuracy: 10.0)
    }

    func testCurrentPaceUsesOnlyTheLast30Seconds() {
        let engine = OutingEngine()
        addRoute(engine, 1.0, 60)
        let lat0 = 19.0 + 60 / 111_195.0
        for s in 1...40 { addAt(engine, fix(60_000 + Int64(s) * 1000, lat0 + 4.0 * Double(s) / 111_195.0)) }
        XCTAssertEqual(engine.snapshot(100_000).currentPaceSKm!, 250.0, accuracy: 10.0)
    }

    func testCurrentPaceWithoutEnoughData() {
        let engine = OutingEngine()
        XCTAssertNil(engine.snapshot(0).currentPaceSKm)
        addAt(engine, fix(0, 19.0))
        addAt(engine, fix(3000, 19.00003))
        XCTAssertNil(engine.snapshot(3000).currentPaceSKm)
    }

    func testCurrentPaceIsHiddenWhenPausedStaleOrTooSlow() {
        let engine = OutingEngine()
        addRoute(engine, 1.4, 60)
        XCTAssertNotNil(engine.snapshot(65_000).currentPaceSKm)
        XCTAssertNil(engine.snapshot(71_000).currentPaceSKm)
        engine.pause(61_000)
        XCTAssertNil(engine.snapshot(62_000).currentPaceSKm)

        let slow = OutingEngine()
        for k in 0...6 { addAt(slow, fix(Int64(k) * 10_000, 19.0 + 5.5 * Double(k) / 111_195.0)) }
        XCTAssertNil(slow.snapshot(60_000).currentPaceSKm)
        XCTAssertEqual(slow.snapshot(60_000).gait, .walk)
    }

    func testGait() {
        let running = OutingEngine()
        addRoute(running, 3.0, 30)
        XCTAssertEqual(running.snapshot(31_000).gait, .run)
        XCTAssertEqual(running.snapshot(37_000).gait, .still)

        let walking = OutingEngine()
        addRoute(walking, 1.2, 30)
        XCTAssertEqual(walking.snapshot(31_000).gait, .walk)
        walking.pause(31_000)
        XCTAssertEqual(walking.snapshot(32_000).gait, .still)

        XCTAssertEqual(OutingEngine().snapshot(0).gait, .still)
    }

    func testGpsLight() {
        XCTAssertEqual(OutingEngine.gpsStatus(accuracyM: 5.0, ageMs: 1_000), .good)
        XCTAssertEqual(OutingEngine.gpsStatus(accuracyM: 10.0, ageMs: 3_000), .good)
        XCTAssertEqual(OutingEngine.gpsStatus(accuracyM: 10.1, ageMs: 1_000), .weak)
        XCTAssertEqual(OutingEngine.gpsStatus(accuracyM: 5.0, ageMs: 3_001), .weak)
        XCTAssertEqual(OutingEngine.gpsStatus(accuracyM: 20.0, ageMs: 10_000), .weak)
        XCTAssertEqual(OutingEngine.gpsStatus(accuracyM: 20.1, ageMs: 1_000), .none)
        XCTAssertEqual(OutingEngine.gpsStatus(accuracyM: 5.0, ageMs: 10_001), .none)
        XCTAssertEqual(OutingEngine.gpsStatus(accuracyM: nil, ageMs: nil), .none)
        XCTAssertEqual(OutingEngine.gpsStatus(accuracyM: 5.0, ageMs: nil), .none)
        XCTAssertEqual(OutingEngine.gpsStatus(accuracyM: -1.0, ageMs: 100), .none)
    }

    func testGpsLightUsesTheLastFixEvenWhenItDidNotCountOrWhenPaused() {
        let engine = OutingEngine()
        XCTAssertEqual(engine.snapshot(0).gpsStatus, .none)
        addAt(engine, fix(1000, 19.0, accuracy: 5.0))
        XCTAssertEqual(engine.snapshot(2_000).gpsStatus, .good)
        addAt(engine, fix(2000, 19.0, accuracy: 40.0))
        XCTAssertEqual(engine.snapshot(2_500).gpsStatus, .none)
        engine.pause(3_000)
        addAt(engine, fix(4000, 19.0, accuracy: 8.0))
        XCTAssertEqual(engine.snapshot(4_500).gpsStatus, .good)
        XCTAssertEqual(engine.snapshot(8_000).gpsStatus, .weak)
    }

    func testCutStepDoesNotMeasureTheJump() {
        let engine = OutingEngine()
        addRoute(engine, 3.0, 10)
        let distance = engine.distanceM
        engine.pause(11_000)
        engine.resume(600_000)
        XCTAssertTrue(addAt(engine, fix(610_000, 19.002)))
        XCTAssertEqual(engine.distanceM, distance, accuracy: 0.0)
    }

    func testFixesWhilePausedDoNotCount() {
        let engine = OutingEngine()
        addRoute(engine, 3.0, 10)
        let distance = engine.distanceM
        engine.pause(11_000)
        XCTAssertFalse(addAt(engine, fix(12_000, 19.001)))
        XCTAssertEqual(engine.distanceM, distance, accuracy: 0.0)
    }

    func testElapsedClockSkipsPauses() {
        let engine = OutingEngine()
        engine.pause(60_000)
        engine.resume(120_000)
        engine.pause(200_000)
        XCTAssertTrue(engine.isPaused)
        XCTAssertEqual(engine.elapsedMs(300_000), 140_000)
        engine.finish(400_000)
        XCTAssertFalse(engine.isPaused)
        XCTAssertEqual(engine.elapsedMs(9_999_999), 400_000 - 60_000 - 200_000)
    }

    func testReplayCutsAtPauses() {
        var fixes: [Fix] = []
        for s in 0...10 { fixes.append(fix(Int64(s) * 1000, 19.0 + 3.0 * Double(s) / 111_195.0)) }
        for s in 0...10 { fixes.append(fix(600_000 + Int64(s) * 1000, 19.01 + 3.0 * Double(s) / 111_195.0)) }
        let replayed = OutingEngine.replay(fixes: fixes, pauses: [PauseSpan(startMs: 20_000, endMs: 590_000)])
        XCTAssertEqual(replayed.distanceM, 60.0, accuracy: 12.0)
        XCTAssertTrue((10...22).contains(replayed.countedFixes().count))
    }

    func testReplaySkipsFixesInsideAPause() {
        var fixes: [Fix] = []
        for s in 0...20 { fixes.append(fix(Int64(s) * 1000, 19.0 + 3.0 * Double(s) / 111_195.0)) }
        let replayed = OutingEngine.replay(fixes: fixes, pauses: [PauseSpan(startMs: 8_000, endMs: 12_000)])
        XCTAssertTrue(replayed.countedFixes().allSatisfy { !(8_000...11_999).contains($0.tMs) })
    }

    func testReplayOfAnOpenPauseIsPaused() {
        let replayed = OutingEngine.replay(fixes: [], pauses: [PauseSpan(startMs: 5_000, endMs: nil)])
        XCTAssertTrue(replayed.isPaused)
    }

    func testLiveLastSplitIsNotSetByReplay() {
        var fixes: [Fix] = []
        for s in 0...400 { fixes.append(fix(Int64(s) * 1000, 19.0 + 3.0 * Double(s) / 111_195.0)) }
        let replayed = OutingEngine.replay(fixes: fixes, pauses: [])
        XCTAssertEqual(replayed.snapshot(400_000).splits.count, 1)
        XCTAssertNil(replayed.lastSplit)

        let live = OutingEngine()
        for f in fixes { live.add(f, receivedMs: f.tMs) }
        XCTAssertEqual(live.lastSplit!.number, 1)
    }

    func testTrailIsRunsOfMovingAndGap() {
        let engine = OutingEngine()
        for s in 0...10 { addAt(engine, fix(Int64(s) * 1000, 19.0 + 3.0 * Double(s) / 111_195.0)) }
        for s in 0...10 { addAt(engine, fix(60_000 + Int64(s) * 1000, 19.001 + 3.0 * Double(s) / 111_195.0)) }
        let trail = engine.snapshot(70_000).trail
        XCTAssertEqual(trail.map(\.kind), [.moving, .gap, .moving])
        XCTAssertEqual(engine.countedFixes().count, trail.reduce(0) { $0 + $1.fixes.count } - 2)
        XCTAssertTrue(OutingEngine().snapshot(0).trail.isEmpty)
    }
}
