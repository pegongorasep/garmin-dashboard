import SwiftUI
import CoreLocation
import AhiCore

/// What the summary shows (numbers of the phone) and what the map draws.
struct OutingSummary: Equatable {
    let id: String
    let distanceM: Double
    let durationMs: Int64
    let trail: [GpsPoint]
    let gaps: Set<Int64>
    let avgPaceSKm: Double?
    let lastSplit: Split?
}

enum OutingPhase {
    /// Ready: the live layout with a start button; GPS warms up but nothing is recorded.
    case ready
    case recover(OutingFolder, OutingState)
    case running
    case summary(OutingSummary)
    case upload(OutingSummary)
}

/// The outing in progress (port of Android `SalidaActividad` + `SalidaActiva` + `ServicioSalida`): CoreLocation in,
/// the pure `OutingEngine` in the middle, files on disk so a killed app can recover. Everything runs on the main thread.
@MainActor
final class OutingController: NSObject, ObservableObject, CLLocationManagerDelegate {
    @Published private(set) var phase: OutingPhase = .ready { didSet { publishLive() } }
    @Published private(set) var snapshot: OutingSnapshot?
    /// The counted route (what the map draws) and the times it is dashed up to; `routeVersion` goes up with each counted fix.
    @Published private(set) var trail: [GpsPoint] = []
    @Published private(set) var gaps: Set<Int64> = []
    @Published private(set) var routeVersion = 0
    @Published private(set) var kmNotice: Split?
    @Published private(set) var authorization: CLAuthorizationStatus
    @Published private(set) var reducedAccuracy = false
    @Published private(set) var readyFix: (point: GpsPoint, receivedMs: Int64)?
    @Published private(set) var serverResult: OutingServerResult?
    @Published var changeFailed = false

    /// One controller for the whole app: closing the screen (the outing keeps running) must not stop it, and the strip over
    /// the web and the Live Activity read from it. Created the first time the outing screen opens.
    static let shared = OutingController()

    private let manager = CLLocationManager()
    private let base = OutingSupport.baseDir
    private var folder: OutingFolder?
    private var state: OutingState?
    private var engine = OutingEngine()
    private var listening = false
    private var lastKmNumber = 0
    private var uploadTask: Task<Void, Never>?

    override init() {
        authorization = manager.authorizationStatus
        super.init()
        manager.delegate = self
        manager.desiredAccuracy = kCLLocationAccuracyBest
        manager.distanceFilter = kCLDistanceFilterNone
        manager.activityType = .fitness
        manager.pausesLocationUpdatesAutomatically = false
        reducedAccuracy = manager.accuracyAuthorization == .reducedAccuracy
        decide()
    }

    deinit { uploadTask?.cancel() }

    static func nowMs() -> Int64 { Int64(Date().timeIntervalSince1970 * 1000) }

    var hasPermission: Bool { authorization == .authorizedWhenInUse || authorization == .authorizedAlways }
    var permissionDenied: Bool { authorization == .denied || authorization == .restricted }
    /// Precise location is needed: with approximate location every fix is worse than the accuracy limit.
    var canMeasure: Bool { hasPermission && !reducedAccuracy }

    /// The screen came back (or opened): everything but a running outing is re-read from disk, as a fresh screen did.
    func viewAppeared() {
        if case .running = phase { return }
        decide()
    }

    /// The screen went away: a running outing continues; the ready-screen GPS warm-up stops (it never runs in the background).
    func viewDisappeared() { stopWarmUp() }

    /// Feeds the strip over the web and the Live Activity with the running (or left unfinished) outing.
    private func publishLive() {
        let live = OutingLive.shared
        switch phase {
        case .running:
            guard let s = state else { return }
            live.set(active: true, paused: s.isPaused, activeMs: s.activeMs(Self.nowMs()), distanceM: engine.distanceM)
            OutingLiveActivity.update(activeMs: s.activeMs(Self.nowMs()), distanceM: engine.distanceM, paused: s.isPaused)
        case .recover(let f, let s):
            let sum = summaryOf(f, s)
            live.set(active: OutingStrip.isActive(isFinished: s.isFinished), paused: true, activeMs: sum.durationMs, distanceM: sum.distanceM)
            OutingLiveActivity.end()
        default:
            live.set(active: false)
            OutingLiveActivity.end()
        }
    }

    // MARK: Decisions (`decidir` on Android)

    func decide() {
        for f in OutingFolder.all(base) {
            guard let s = f.readState() else { continue }
            if s.isFinished && s.saved {
                let summary = summaryOf(f, s)
                phase = .upload(summary)
                startUpload(f, summary)
            } else if s.isFinished {
                phase = .summary(summaryOf(f, s))
            } else {
                phase = .recover(f, s)
            }
            stopWarmUp()
            return
        }
        phase = .ready
        if authorization == .notDetermined { manager.requestWhenInUseAuthorization() }
        startWarmUp()
    }

    private func summaryOf(_ f: OutingFolder, _ s: OutingState) -> OutingSummary {
        let e = s.replay(f.readPoints())
        return OutingSummary(id: s.id, distanceM: e.distanceM, durationMs: s.activeMs(0),
                             trail: e.countedFixes().map(GpsPoint.init), gaps: e.gapBeforeMs(), avgPaceSKm: e.avgPaceSKm(), lastSplit: e.lastSplit)
    }

    // MARK: Location

    /// Ready-screen updates only warm the GPS up (they are not recorded and never run in the background).
    func startWarmUp() {
        guard canMeasure, case .ready = phase else { return }
        manager.allowsBackgroundLocationUpdates = false
        manager.startUpdatingLocation()
    }

    func stopWarmUp() {
        if case .running = phase { return }
        manager.stopUpdatingLocation()
        readyFix = nil
    }

    private func startRecording() {
        guard !listening else { return }
        manager.allowsBackgroundLocationUpdates = true
        manager.showsBackgroundLocationIndicator = true
        manager.startUpdatingLocation()
        listening = true
    }

    private func stopRecording() {
        guard listening else { return }
        manager.stopUpdatingLocation()
        manager.allowsBackgroundLocationUpdates = false
        listening = false
    }

    func requestPermission() {
        if permissionDenied || reducedAccuracy {
            if let url = URL(string: UIApplication.openSettingsURLString) { UIApplication.shared.open(url) }
        } else {
            manager.requestWhenInUseAuthorization()
        }
    }

    nonisolated func locationManagerDidChangeAuthorization(_ manager: CLLocationManager) {
        Task { @MainActor in
            self.authorization = manager.authorizationStatus
            self.reducedAccuracy = manager.accuracyAuthorization == .reducedAccuracy
            if case .ready = self.phase { self.canMeasure ? self.startWarmUp() : self.manager.stopUpdatingLocation() }
        }
    }

    nonisolated func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        Task { @MainActor in for l in locations { self.receive(l) } }
    }

    nonisolated func locationManager(_ manager: CLLocationManager, didFailWithError error: Error) {
        // A failed update only means no fix for now (the GPS light shows it); nothing else to do.
    }

    private func receive(_ l: CLLocation) {
        let nowMs = Self.nowMs()
        switch phase {
        case .ready:
            readyFix = (GpsPoint(tMs: 0, lat: l.coordinate.latitude, lon: l.coordinate.longitude,
                                 accuracy: l.horizontalAccuracy >= 0 ? l.horizontalAccuracy : noAccuracyM, alt: nil), nowMs)
        case .running:
            guard let s = state, let f = folder, !s.isFinished else { return }
            let fix = Fix.make(timeMs: Int64(l.timestamp.timeIntervalSince1970 * 1000), lat: l.coordinate.latitude,
                               lon: l.coordinate.longitude, horizontalAccuracy: l.horizontalAccuracy,
                               verticalAccuracy: l.verticalAccuracy, altitude: l.altitude, startMs: s.startMs)
            if fix.tMs < 0 { return }
            if !s.isPaused { f.append(GpsPoint(fix)) }
            if engine.add(fix, receivedMs: nowMs - s.startMs) { updateRoute() }
            refresh()
        default: break
        }
    }

    // MARK: Actions

    func start() {
        guard canMeasure else { requestPermission(); return }
        let now = Self.nowMs()
        let s = OutingState(id: UUID().uuidString, startMs: now, zone: TimeZone.current.identifier, rules: OutingSupport.currentRules())
        let f = OutingFolder(dir: OutingFolder.root(base).appendingPathComponent(s.id))
        f.saveState(s)
        begin(f, s, previous: [])
        OutingSync.syncMonito()   // in the background; the outing never waits for it
    }

    func resumeRecovered(_ f: OutingFolder, _ s: OutingState) {
        guard canMeasure else { requestPermission(); return }
        let points = f.readPoints()
        let last = s.startMs + (points.last?.tMs ?? 0)
        let new = s.recovering(lastMs: last, now: Self.nowMs())
        f.saveState(new)
        begin(f, new, previous: points)
    }

    func finishRecovered(_ f: OutingFolder, _ s: OutingState) {
        let last = s.startMs + (f.readPoints().last?.tMs ?? 0)
        let end = s.finishing(last)
        f.saveState(end)
        phase = .summary(summaryOf(f, end))
    }

    private func begin(_ f: OutingFolder, _ s: OutingState, previous: [GpsPoint]) {
        folder = f
        state = s
        engine = s.replay(previous)
        lastKmNumber = 0
        stopWarmUp()
        phase = .running
        updateRoute()
        if !s.isPaused { startRecording() }
        refresh()
    }

    func pauseOrResume() {
        guard let s = state, let f = folder else { return }
        let now = Self.nowMs()
        if s.isPaused {
            engine.resume(now - s.startMs)
            state = s.resuming(now)
            startRecording()
        } else {
            engine.pause(now - s.startMs)
            state = s.pausing(now)
            stopRecording()
        }
        if let n = state { f.saveState(n) }
        refresh()
    }

    func finish() {
        guard let s = state, let f = folder else { return }
        let now = Self.nowMs()
        engine.finish(now - s.startMs)
        let end = s.finishing(now)
        f.saveState(end)
        stopRecording()
        state = nil
        phase = .summary(summaryOf(f, end))
    }

    func save(_ summary: OutingSummary) {
        let f = OutingFolder(dir: OutingFolder.root(base).appendingPathComponent(summary.id))
        guard var s = f.readState() else { return }
        s.saved = true
        f.saveState(s)
        phase = .upload(summary)
        startUpload(f, summary)
    }

    func discard(_ summary: OutingSummary) {
        OutingFolder(dir: OutingFolder.root(base).appendingPathComponent(summary.id)).delete()
        decide()
    }

    /// Uploads with a growing wait between tries (the WorkManager backoff of Android) until it goes up or the screen goes away.
    private func startUpload(_ f: OutingFolder, _ summary: OutingSummary) {
        uploadTask?.cancel()
        uploadTask = Task { [weak self] in
            var wait: UInt64 = 30
            while !Task.isCancelled {
                guard let session = SessionStore.read() else { return }
                switch await OutingUploader.upload(f, api: OutingSupport.api(session: session)) {
                case .uploaded(let r):
                    self?.serverResult = r
                    DataRefresh.shared.listener?()   // the web page re-fetches data.json when it is showing
                    OutingUploadSignal.uploaded = true
                    return
                case .failed: return
                case .retryLater:
                    try? await Task.sleep(nanoseconds: wait * 1_000_000_000)
                    wait = min(wait * 2, 600)
                }
            }
        }
    }

    func changeType(to type: String, id: String) {
        Task {
            if case .ok = await OutingSupport.api().changeOutingType(id: id, type: type) {
                if let r = serverResult {
                    serverResult = OutingServerResult(distanceM: r.distanceM, durationS: r.durationS, movingS: r.movingS,
                                                      paceSKm: r.paceSKm, type: type, activityId: r.activityId)
                }
                changeFailed = false
            } else { changeFailed = true }
        }
    }

    // MARK: View state

    /// What the screen shows at the wall-clock time `now` (called every second and after each fix).
    func refresh() {
        guard let s = state else { return }
        let rel = Self.nowMs() - s.startMs
        let snap = engine.snapshot(rel)
        snapshot = snap
        if case .running = phase { publishLive() }
        if let km = snap.lastSplit, km.number != lastKmNumber {
            if lastKmNumber != 0 { UINotificationFeedbackGenerator().notificationOccurred(.success) }   // a short buzz at each km
            lastKmNumber = km.number
            kmNotice = km
            Task {
                try? await Task.sleep(nanoseconds: 4_000_000_000)
                if self.kmNotice?.number == km.number { self.kmNotice = nil }
            }
        }
    }

    private func updateRoute() {
        trail = engine.countedFixes().map(GpsPoint.init)
        gaps = engine.gapBeforeMs()
        routeVersion += 1
    }

    var isPaused: Bool { state?.isPaused ?? false }
    var activeMs: Int64 { state?.activeMs(Self.nowMs()) ?? 0 }
    var rulesInUse: OutingRules { state?.rules ?? OutingSupport.currentRules() }
}

/// Tells the web view (after the screen closes) that something went up and the page should re-fetch its data.
enum OutingUploadSignal { @MainActor static var uploaded = false }
