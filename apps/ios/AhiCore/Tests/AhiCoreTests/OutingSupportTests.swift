import XCTest
@testable import AhiCore

private func tempDir() -> URL {
    let u = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
    try? FileManager.default.createDirectory(at: u, withIntermediateDirectories: true)
    return u
}

/// Twin of Android `FormatoSalidaTest`.
final class OutingFormatTests: XCTestCase {
    func testFormats() {
        XCTAssertEqual(OutingFormat.distance(2300.0), "2.30")
        XCTAssertEqual(OutingFormat.time(1_865_000), "31:05")
        XCTAssertEqual(OutingFormat.time(3_723_000), "1:02:03")
        XCTAssertEqual(OutingFormat.pace(342.0), "5:42")
        XCTAssertEqual(OutingFormat.paceOrDash(nil), "–:––")
        XCTAssertEqual(OutingFormat.paceOrDash(360.0), "6:00")
        XCTAssertEqual(OutingFormat.time(-5), "00:00")
    }

    func testMilesFormats() {
        XCTAssertEqual(OutingFormat.distance(1609.344, .miles), "1.00")
        XCTAssertEqual(OutingFormat.distanceUnit(.miles), "mi")
        XCTAssertEqual(OutingFormat.paceUnit(.miles), "/mi")
        XCTAssertEqual(OutingFormat.paceUnit(), "/km")
        XCTAssertEqual(OutingFormat.pace(360.0, .miles), "9:39")
        XCTAssertEqual(OutingFormat.paceOrDash(nil, .miles), "–:––")
    }
}

/// Twin of Android `EstadoSalidaTest` and `CarpetaSalidaTest`.
final class OutingStateTests: XCTestCase {
    func testActiveTimeWithoutPauses() {
        let e = OutingState(id: "x", startMs: 1_000_000, zone: "UTC")
            .pausing(1_060_000).resuming(1_120_000).pausing(1_200_000)
        XCTAssertTrue(e.isPaused)
        XCTAssertEqual(e.activeMs(1_300_000), 140_000)
        let end = e.finishing(1_400_000)
        XCTAssertFalse(end.isPaused)
        XCTAssertEqual(end.endedMs, 1_400_000)
        XCTAssertEqual(end.activeMs(9_999_999), 400_000 - 60_000 - 200_000)
    }

    func testRecoveringMarksAPauseFromTheLastPoint() {
        let e = OutingState(id: "x", startMs: 0, zone: "UTC").recovering(lastMs: 100_000, now: 500_000)
        XCTAssertFalse(e.isPaused)
        XCTAssertEqual(e.activeMs(500_000), 100_000)
    }

    func testWritesAndReadsPoints() {
        let c = OutingFolder(dir: tempDir().appendingPathComponent("abc"))
        let a = GpsPoint(tMs: 0, lat: 19.4326, lon: -99.1332, accuracy: 4.5, alt: 2240.0)
        let b = GpsPoint(tMs: 1000, lat: 19.43261, lon: -99.13321, accuracy: 3.0, alt: nil)
        c.append(a); c.append(b)
        XCTAssertEqual(c.readPoints(), [a, b])
        XCTAssertEqual(OutingFolder.line(a), "0,19.4326,-99.1332,4.5,2240.0")
        XCTAssertEqual(OutingFolder.line(b), "1000,19.43261,-99.13321,3.0,")
    }

    func testABrokenLastLineIsIgnored() throws {
        let c = OutingFolder(dir: tempDir().appendingPathComponent("abc"))
        c.append(GpsPoint(tMs: 0, lat: 19.0, lon: -99.0, accuracy: 5.0, alt: nil))
        let h = try FileHandle(forWritingTo: c.dir.appendingPathComponent("points.csv"))
        _ = try h.seekToEnd(); try h.write(contentsOf: Data("1000,19.00".utf8)); try h.close()
        XCTAssertEqual(c.readPoints().count, 1)
    }

    func testNoFileNoPoints() {
        XCTAssertTrue(OutingFolder(dir: tempDir().appendingPathComponent("none")).readPoints().isEmpty)
    }

    func testStateIsSavedAndRecovered() {
        let c = OutingFolder(dir: tempDir().appendingPathComponent("abc"))
        let e = OutingState(id: "abc", startMs: 1_000, zone: "America/Mexico_City").pausing(2_000).resuming(3_000).pausing(4_000)
        c.saveState(e)
        XCTAssertEqual(c.readState(), e)
        var t = e.finishing(5_000)
        t.saved = true
        c.saveState(t)
        let read = c.readState()!
        XCTAssertTrue(read.isFinished && read.saved)
        XCTAssertEqual(read, t)
    }

    func testBrokenOrMissingStateIsNil() throws {
        let c = OutingFolder(dir: tempDir().appendingPathComponent("abc"))
        XCTAssertNil(c.readState())
        try FileManager.default.createDirectory(at: c.dir, withIntermediateDirectories: true)
        try "{ roto".write(to: c.dir.appendingPathComponent("state.json"), atomically: true, encoding: .utf8)
        XCTAssertNil(c.readState())
    }

    func testListsAndDeletes() {
        let base = tempDir()
        let c = OutingFolder(dir: OutingFolder.root(base).appendingPathComponent("u1"))
        c.saveState(OutingState(id: "u1", startMs: 0, zone: "UTC"))
        c.append(GpsPoint(tMs: 0, lat: 1.0, lon: 2.0, accuracy: 3.0, alt: nil))
        let all = OutingFolder.all(base)
        XCTAssertEqual(all.count, 1)
        XCTAssertEqual(all[0].readState()?.id, "u1")
        XCTAssertEqual(OutingFolder.firstUnfinished(base)?.1.id, "u1")
        c.delete()
        XCTAssertTrue(OutingFolder.all(base).isEmpty)
        XCTAssertNil(OutingFolder.firstUnfinished(base))
    }

    func testContractHasTheExactShape() throws {
        let e = OutingState(id: "11111111-2222-3333-4444-555555555555", startMs: 1_766_041_262_000, zone: "America/Mexico_City")
            .pausing(1_766_041_322_000).resuming(1_766_041_352_000).finishing(1_766_041_562_000)
        let pts = [GpsPoint(tMs: 0, lat: 19.4, lon: -99.1, accuracy: 4.0, alt: 2240.5),
                   GpsPoint(tMs: 1000, lat: 19.40001, lon: -99.10001, accuracy: 3.5, alt: nil)]
        let j = try XCTUnwrap(OutingContract.json(e, points: pts, distanceM: 5123.4))
        XCTAssertEqual(Set(j.keys), ["id", "inicio", "fin", "zona", "pausas", "puntos", "celular", "rules_version"])
        XCTAssertEqual(j["inicio"] as? String, "2025-12-18T07:01:02Z")
        XCTAssertEqual(j["fin"] as? String, "2025-12-18T07:06:02Z")
        XCTAssertEqual(j["zona"] as? String, "America/Mexico_City")
        let pa = j["pausas"] as! [[String]]
        XCTAssertEqual(pa, [["2025-12-18T07:02:02Z", "2025-12-18T07:02:32Z"]])
        let pu = j["puntos"] as! [[Any]]
        XCTAssertEqual(pu.count, 2)
        XCTAssertEqual(pu[0].count, 5)
        XCTAssertEqual(pu[0][4] as? Double, 2240.5)
        XCTAssertTrue(pu[1][4] is NSNull)
        let ce = j["celular"] as! [String: Int64]
        XCTAssertEqual(ce["distancia_m"], 5123)
        XCTAssertEqual(ce["duracion_s"], 270)
        XCTAssertEqual(j["rules_version"] as? Int, OutingRules().version)
        XCTAssertNil(OutingContract.json(OutingState(id: "x", startMs: 0, zone: "UTC"), points: [], distanceM: 0))
        // It must be valid JSON for the wire.
        XCTAssertNoThrow(try JSONSerialization.data(withJSONObject: j))
    }

    func testServerResultIsRead() {
        let r = OutingContract.parseResult(["tipo": "correr", "distancia_m": 5120.5, "duracion_s": 1800, "movimiento_s": 1750,
                                            "ritmo_s_km": 341.0, "actividad_id": 77])
        XCTAssertEqual(r, OutingServerResult(distanceM: 5120.5, durationS: 1800, movingS: 1750, paceSKm: 341.0, type: "correr", activityId: 77))
        XCTAssertNil(OutingContract.parseResult(["tipo": "correr"]))
        XCTAssertNil(OutingContract.parseResult(["ritmo_s_km": NSNull(), "distancia_m": 1])?.paceSKm)
    }

    func testRulesRoundTripThroughTheSavedJSON() {
        let r = OutingRules.fromValues(version: 5, values: ["min_step_m": 3.0])
        XCTAssertEqual(GpsRulesJSON.parse(GpsRulesJSON.toJSON(r)), r)
        XCTAssertNil(GpsRulesJSON.parse(["version": 0, "rules": [:]]))
        XCTAssertNil(GpsRulesJSON.parse(["version": 2]))
    }
}

/// Twin of Android `MonitoLocalTest`.
final class MonitoRulesTests: XCTestCase {
    private let dataJs = #"window.AHI_MONITO_DATA = {"foto": null, "reloj": false, "zonas": [{"id": "mx", "nombre": "México", "viste": []}, {"id": "es", "nombre": "España", "viste": ["a"]}], "zona_inicial": "es"};"#

    private func package(_ hash: String, extra: [String: String] = [:]) -> MonitoPackage {
        MonitoPackage(hash: hash, files: ["monito_salida.html": "<html>\(hash)</html>", "monito_datos.js": dataJs].merging(extra) { $1 })
    }

    func testPoseAndSide() {
        XCTAssertEqual(MonitoRules.pose(.still), "quieto")
        XCTAssertEqual(MonitoRules.pose(.walk), "camina")
        XCTAssertEqual(MonitoRules.pose(.run), "corre")
        XCTAssertEqual(MonitoRules.side(1), "der")
        XCTAssertEqual(MonitoRules.side(-1), "izq")
        // Moving west faces left, east faces right (0.0003 degrees of longitude is about 32 m at the equator).
        func pt(_ lon: Double) -> GpsPoint { GpsPoint(tMs: 0, lat: 0, lon: lon, accuracy: 5, alt: nil) }
        XCTAssertEqual(MonitoRules.facing([pt(0), pt(-0.0003)], previous: 1), -1)
        XCTAssertEqual(MonitoRules.facing([pt(0), pt(0.0003)], previous: -1), 1)
        XCTAssertEqual(MonitoRules.facing([pt(0), pt(0.00001)], previous: -1), -1)
    }

    func testHashDecision() {
        XCTAssertTrue(MonitoRules.shouldDownload(remote: "abc", local: nil))
        XCTAssertTrue(MonitoRules.shouldDownload(remote: "abc", local: "xyz"))
        XCTAssertFalse(MonitoRules.shouldDownload(remote: "abc", local: "abc"))
        XCTAssertFalse(MonitoRules.shouldDownload(remote: "", local: nil))
    }

    func testDangerousNamesAreNotAllowed() {
        XCTAssertTrue(MonitoRules.validName("corredor.js"))
        for bad in ["../x.js", "a/b.js", "..", ".hash", ""] { XCTAssertFalse(MonitoRules.validName(bad), bad) }
    }

    func testReadsZonesAndChooses() {
        let d = MonitoRules.parseData(dataJs)!
        XCTAssertEqual(d.zones, [MonitoZone(id: "mx", name: "México"), MonitoZone(id: "es", name: "España")])
        XCTAssertEqual(d.initialZone, "es")
        XCTAssertTrue(MonitoRules.shouldPick(d))
        XCTAssertEqual(MonitoRules.chosenZone(saved: "mx", d), "mx")
        XCTAssertEqual(MonitoRules.chosenZone(saved: "zz", d), "es")
        XCTAssertEqual(MonitoRules.chosenZone(saved: nil, d), "es")
        XCTAssertFalse(MonitoRules.shouldPick(MonitoData(zones: Array(d.zones.prefix(1)), initialZone: "mx")))
        XCTAssertNil(MonitoRules.parseData("basura"))
        XCTAssertNil(MonitoRules.parseData("window.AHI_MONITO_DATA = {roto"))
    }

    func testInstallsAndReplacesWhole() throws {
        let base = tempDir()
        let c = MonitoFolder(base: base)
        XCTAssertFalse(c.isReady())
        XCTAssertTrue(c.install(package("h1")))
        XCTAssertTrue(c.isReady())
        XCTAssertEqual(c.hash(), "h1")
        XCTAssertEqual(try String(contentsOf: c.dir.appendingPathComponent("monito_salida.html")), "<html>h1</html>")
        XCTAssertEqual(c.data()?.zones.count, 2)
        XCTAssertTrue(c.install(package("h2", extra: ["corredor.js": "x"])))
        XCTAssertEqual(c.hash(), "h2")
        XCTAssertEqual(try String(contentsOf: c.dir.appendingPathComponent("corredor.js")), "x")
        XCTAssertFalse(FileManager.default.fileExists(atPath: base.appendingPathComponent("monito.nuevo").path))
        XCTAssertFalse(FileManager.default.fileExists(atPath: base.appendingPathComponent("monito.viejo").path))
    }

    func testFailureKeepsTheOldOne() {
        let base = tempDir()
        let c = MonitoFolder(base: base)
        XCTAssertTrue(c.install(package("h1")))
        XCTAssertFalse(c.install(package("h2", extra: ["../fuera.js": "x"])))
        XCTAssertFalse(c.install(MonitoPackage(hash: "h3", files: ["monito_datos.js": dataJs])))
        XCTAssertFalse(FileManager.default.fileExists(atPath: base.appendingPathComponent("fuera.js").path))
        XCTAssertEqual(c.hash(), "h1")
        XCTAssertTrue(c.isReady())
    }
}

/// Twin of Android `MapaSalidaTest` (route colors).
final class OutingMapTests: XCTestCase {
    private func line(_ speeds: [Double], gapAt: Int = -1) -> [GpsPoint] {
        var out = [GpsPoint(tMs: 0, lat: 0, lon: 0, accuracy: 5, alt: nil)]
        var t: Int64 = 0, lon = 0.0
        for (i, v) in speeds.enumerated() {
            let dt: Int64 = i == gapAt ? 12_000 : 1_000
            t += dt
            lon += v * (Double(dt) / 1000.0) / 111_195.08
            out.append(GpsPoint(tMs: t, lat: 0, lon: lon, accuracy: 5, alt: nil))
        }
        return out
    }

    func testLevelsAreRelativeToTheOuting() {
        let n = OutingMap.levels(line(Array(repeating: 2.0, count: 30) + Array(repeating: 4.0, count: 30)))
        XCTAssertEqual(n.count, 60)
        XCTAssertLessThan(n[5], n[55])
        XCTAssertEqual(n[2], 0)
        XCTAssertEqual(n[58], OutingMap.levelCount - 1)
        let double = OutingMap.levels(line(Array(repeating: 4.0, count: 30) + Array(repeating: 8.0, count: 30)))
        XCTAssertEqual(n, double)
    }

    func testConstantPaceIsMidAndOutliersDoNotFlatten() {
        let n = OutingMap.levels(line(Array(repeating: 3.0, count: 20)))
        XCTAssertTrue(n.allSatisfy { $0 == OutingMap.levelCount / 2 })
        var v = (0..<50).map { $0 % 2 == 0 ? 2.5 : 3.5 }
        v[10] = 50.0
        XCTAssertGreaterThan(Set(OutingMap.levels(line(v))).count, 3)
    }

    func testGapsAreMarked() {
        let l = line(Array(repeating: 3.0, count: 10), gapAt: 4)
        let n = OutingMap.levels(l, gapEnds: [l[5].tMs])
        XCTAssertEqual(n[4], OutingMap.gap)
        XCTAssertTrue(n.enumerated().filter { $0.offset != 4 }.allSatisfy { $0.element >= 0 })
        XCTAssertEqual(OutingMap.levels([]).count, 0)
        XCTAssertEqual(OutingMap.levels(line([])).count, 0)
    }

    func testALongStopWithoutAGapIsNotDashed() {
        // 12 s between two points, but the engine did not call it a gap.
        XCTAssertTrue(OutingMap.levels(line(Array(repeating: 3.0, count: 10), gapAt: 4)).allSatisfy { $0 >= 0 })
    }

    func testGradientEnds() {
        XCTAssertEqual(OutingMap.color(level: OutingMap.gap), OutingMap.colorGap)
        XCTAssertNotEqual(OutingMap.color(level: 0), OutingMap.color(level: OutingMap.levelCount - 1))
    }

    func testPercentile() {
        let a = [0.0, 10.0, 20.0, 30.0, 40.0]
        XCTAssertEqual(OutingMap.percentile(a, 0.0), 0.0, accuracy: 1e-9)
        XCTAssertEqual(OutingMap.percentile(a, 0.5), 20.0, accuracy: 1e-9)
        XCTAssertEqual(OutingMap.percentile(a, 0.9), 36.0, accuracy: 1e-9)
    }
}

final class OutingUploaderTests: XCTestCase {
    private struct Fake: HttpTransport {
        let status: Int?
        let body: String
        func send(_ request: HttpRequest) async throws -> HttpResponse {
            guard let status else { throw URLError(.notConnectedToInternet) }
            XCTAssertEqual(request.url, "https://x.test/api/app/salida")
            return HttpResponse(status: status, body: Data(body.utf8))
        }
    }

    private func savedFolder(_ base: URL, saved: Bool = true) -> OutingFolder {
        let f = OutingFolder(dir: OutingFolder.root(base).appendingPathComponent("u1"))
        var s = OutingState(id: "u1", startMs: 1_766_041_262_000, zone: "UTC").finishing(1_766_041_562_000)
        s.saved = saved
        f.saveState(s)
        f.append(GpsPoint(tMs: 0, lat: 19.4, lon: -99.1, accuracy: 4.0, alt: nil))
        return f
    }

    private func api(_ status: Int?, _ body: String = "{}") -> AppAPI { AppAPI(base: "https://x.test/", transport: Fake(status: status, body: body)) }
    private let ok = #"{"tipo":"caminar","distancia_m":10,"duracion_s":300,"movimiento_s":290,"ritmo_s_km":null,"actividad_id":3}"#

    func testUploadedOutingFolderIsDeleted() async {
        let base = tempDir(); let f = savedFolder(base)
        let r = await OutingUploader.upload(f, api: api(200, ok))
        XCTAssertEqual(r, .uploaded(OutingServerResult(distanceM: 10, durationS: 300, movingS: 290, paceSKm: nil, type: "caminar", activityId: 3)))
        XCTAssertTrue(OutingFolder.all(base).isEmpty)
    }

    func testNetworkAndServerTroubleKeepTheFolder() async {
        let base = tempDir(); let f = savedFolder(base)
        let down = await OutingUploader.upload(f, api: api(nil))
        XCTAssertEqual(down, .retryLater)
        let limited = await OutingUploader.upload(f, api: api(429))
        XCTAssertEqual(limited, .retryLater)
        let expired = await OutingUploader.upload(f, api: api(401))
        XCTAssertEqual(expired, .failed)
        let garbage = await OutingUploader.upload(f, api: api(200, "no"))
        XCTAssertEqual(garbage, .retryLater)   // an unreadable 2xx is treated as network, like Android's `llamar`
        XCTAssertEqual(OutingFolder.all(base).count, 1)
    }

    func testOnlyFinishedAndSavedOutingsAreUploadedOnOpen() async {
        let base = tempDir(); _ = savedFolder(base, saved: false)
        let none = await OutingUploader.uploadPending(base: base, api: api(200, ok))
        XCTAssertEqual(none, 0)
        let f = OutingFolder(dir: OutingFolder.root(base).appendingPathComponent("u1"))
        var s = f.readState()!; s.saved = true; f.saveState(s)
        let one = await OutingUploader.uploadPending(base: base, api: api(200, ok))
        XCTAssertEqual(one, 1)
    }

    func testFixFromCoreLocationValues() {
        let f = Fix.make(timeMs: 5_000, lat: 1, lon: 2, horizontalAccuracy: -1, verticalAccuracy: -1, altitude: 3, startMs: 1_000)
        XCTAssertEqual(f, Fix(tMs: 4_000, lat: 1, lon: 2, accuracyM: noAccuracyM, altM: nil))
        XCTAssertEqual(Fix.make(timeMs: 5_000, lat: 1, lon: 2, horizontalAccuracy: 6, verticalAccuracy: 4, altitude: 3, startMs: 1_000).altM, 3)
    }
}

final class OutingStripTests: XCTestCase {
    func testActiveOnlyWhileUnfinished() {
        XCTAssertTrue(OutingStrip.isActive(isFinished: false))
        XCTAssertFalse(OutingStrip.isActive(isFinished: true))
        XCTAssertFalse(OutingStrip.isActive(isFinished: nil))
    }

    func testTextPieces() {
        XCTAssertEqual(OutingStrip.time(activeMs: 1_865_000), "31:05")
        XCTAssertEqual(OutingStrip.km(distanceM: 2340), "2.3")
        XCTAssertEqual(OutingStrip.km(distanceM: -5), "0.0")
    }

    func testLiveActivityUpdateThrottle() {
        XCTAssertTrue(OutingStrip.shouldUpdate(lastDistanceM: nil, distanceM: 0, lastPaused: nil, paused: false))
        XCTAssertFalse(OutingStrip.shouldUpdate(lastDistanceM: 100, distanceM: 105, lastPaused: false, paused: false))
        XCTAssertTrue(OutingStrip.shouldUpdate(lastDistanceM: 100, distanceM: 110, lastPaused: false, paused: false))
        XCTAssertTrue(OutingStrip.shouldUpdate(lastDistanceM: 100, distanceM: 101, lastPaused: false, paused: true))
    }
}
