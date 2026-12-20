import SwiftUI
import MapKit
import WebKit
import AhiCore

/// What the monito overlay shows right now: `AhiMonito.poner({zona, pose, lado})` (docs/CONTRATO_APP.md).
struct MonitoState: Equatable {
    var zone: String?
    var pose: String
    var side: String
}

/// How the camera behaves.
enum MapMode: Equatable {
    /// Follows the last point in steps (500 m, 1 km, 2 km...), only zooming out.
    case follow
    /// The person moved the map; nothing moves it until «Center» or «Fit».
    case free
    /// The whole route fits (summary, or the «fit» button).
    case fit
}

/// The map (MapKit, route colored by pace) with the monito overlay on the runner's position. UIKit under SwiftUI:
/// every frame is explicit, nothing relies on intrinsic size (the 0-height WebView bug of docs/CONTRATO_APP.md §5).
struct RouteMapView: UIViewRepresentable {
    let trail: [GpsPoint]
    let gaps: Set<Int64>
    let version: Int
    let live: Bool
    let isLight: Bool
    /// Space under the floating card and the controls, in points (the map frames the route in the free band).
    let insetTop: CGFloat
    let insetBottom: CGFloat
    @Binding var mode: MapMode
    let fitToken: Int
    /// Fit the whole route once, as soon as the map has a size (the summary).
    let fitFirst: Bool
    let monito: MonitoState?
    let monitoFolder: MonitoFolder
    let monitoVersion: Int
    let onTapMonito: (() -> Void)?

    func makeUIView(context: Context) -> RouteMapContainer {
        let c = RouteMapContainer(frame: .zero)
        c.map.delegate = context.coordinator
        context.coordinator.container = c
        c.onLayout = { [weak coordinator = context.coordinator] in coordinator?.laidOut() }
        c.onUserMoved = { [weak c] in
            guard c != nil else { return }
            DispatchQueue.main.async { context.coordinator.parent.mode = .free }
        }
        return c
    }

    func updateUIView(_ c: RouteMapContainer, context: Context) {
        let co = context.coordinator
        let previous = co.parent
        co.parent = self
        c.overrideUserInterfaceStyle = isLight ? .light : .dark
        c.insetTop = insetTop; c.insetBottom = insetBottom
        c.monitoEnabled = live && monito != nil && !trail.isEmpty
        c.onTapMonito = onTapMonito
        if previous.version != version || previous.trail.count != trail.count || previous.live != live { co.redraw(trail: trail, gaps: gaps) }
        if monitoVersion != previous.monitoVersion || !c.monitoLoaded { c.loadMonito(monitoFolder) }
        if let m = monito { c.setMonito(m) }
        if previous.fitToken != fitToken { co.fitAll() }
        if previous.mode != mode && mode == .follow { co.resetFollow() }
        co.applyMode(animated: previous.version != version || previous.mode != mode)
        c.placeMonito(at: trail.last)
    }

    func makeCoordinator() -> Coordinator { Coordinator(self) }

    final class Coordinator: NSObject, MKMapViewDelegate {
        var parent: RouteMapView
        weak var container: RouteMapContainer?
        private var zoomStep = 0   // follow-mode zoom step: 500 m * 2^step
        private var followed = false
        private var lastDrawn = Date.distantPast
        private var drawnCount = 0

        init(_ p: RouteMapView) { parent = p }

        /// Draws the route: one polyline per run of the same pace level (gaps dashed). Throttled while live (2 s).
        func redraw(trail: [GpsPoint], gaps: Set<Int64>) {
            guard let map = container?.map else { return }
            let now = Date()
            if parent.live && trail.count != drawnCount && now.timeIntervalSince(lastDrawn) < 2 && drawnCount > 0 { return }
            lastDrawn = now; drawnCount = trail.count
            map.removeOverlays(map.overlays)
            guard trail.count >= 2 else { return }
            let levels = OutingMap.levels(trail, gapEnds: gaps)
            var run: [CLLocationCoordinate2D] = [coord(trail[0])]
            var runLevel = levels[0]
            var overlays: [MKPolyline] = []
            func flush() {
                guard run.count >= 2 else { return }
                let p = MKPolyline(coordinates: run, count: run.count)
                p.title = String(runLevel)
                overlays.append(p)
            }
            for i in 0..<levels.count {
                if levels[i] != runLevel { flush(); run = [coord(trail[i])]; runLevel = levels[i] }
                run.append(coord(trail[i + 1]))
            }
            flush()
            map.addOverlays(overlays)
        }

        private var fittedFirst = false

        /// The map got a size: the first fit (summary) and the first follow happen here, never at zero size.
        func laidOut() {
            if parent.fitFirst && !fittedFirst && !parent.trail.isEmpty { fittedFirst = true; fitAll() }
            else if !parent.fitFirst { applyMode(animated: false) }
            container?.placeMonito(at: parent.trail.last)
        }

        func resetFollow() { followed = false }

        private func coord(_ p: GpsPoint) -> CLLocationCoordinate2D { CLLocationCoordinate2D(latitude: p.lat, longitude: p.lon) }

        func mapView(_ mapView: MKMapView, rendererFor overlay: MKOverlay) -> MKOverlayRenderer {
            guard let line = overlay as? MKPolyline else { return MKOverlayRenderer(overlay: overlay) }
            let level = Int(line.title ?? "-1") ?? -1
            let r = MKPolylineRenderer(polyline: line)
            let c = OutingMap.color(level: level)
            r.strokeColor = UIColor(red: CGFloat((c >> 16) & 0xFF) / 255, green: CGFloat((c >> 8) & 0xFF) / 255, blue: CGFloat(c & 0xFF) / 255, alpha: 1)
            r.lineWidth = 6
            r.lineCap = .round; r.lineJoin = .round
            if level < 0 { r.lineDashPattern = [2, 10] }
            return r
        }

        func mapViewDidChangeVisibleRegion(_ mapView: MKMapView) { container?.placeMonito(at: parent.trail.last) }

        func applyMode(animated: Bool) {
            guard let c = container else { return }
            switch parent.mode {
            case .free: break
            case .fit: fitAll()
            case .follow:
                guard let last = parent.trail.last else { return }
                follow(c, last, animated: animated)
            }
        }

        /// The map side (in meters) is 500 m at first and doubles when the route no longer fits inside 60 % of it.
        /// The camera moves only when the runner passes 80 % of the way to the edge of the free band (or the zoom changed).
        private func follow(_ c: RouteMapContainer, _ last: GpsPoint, animated: Bool) {
            let mPerPoint = MKMapPointsPerMeterAtLatitude(last.lat)
            let width = Double(max(c.bounds.width, 1)), height = Double(max(c.bounds.height, 1))
            let band = max(height - Double(c.insetTop + c.insetBottom), 1)
            let short = min(width, band)
            let rect = routeRect()
            func sizes() -> (side: Double, w: Double, h: Double) {
                let side = 500.0 * pow(2.0, Double(zoomStep)) * mPerPoint
                return (side, side * width / short, side * height / short)
            }
            while true {
                let s = sizes()
                let bandH = s.side * band / short
                if rect.size.width <= 0.6 * s.w && rect.size.height <= 0.6 * bandH { break }
                zoomStep += 1
            }
            let t = sizes()
            let p = c.map.convert(coord(last), toPointTo: c.map)
            let free = CGRect(x: 0, y: c.insetTop, width: c.bounds.width, height: CGFloat(band))
            let currentSide = c.map.visibleMapRect.size.width / width * short
            let sameZoom = abs(currentSide - t.side) / t.side < 0.05
            if followed && sameZoom && free.insetBy(dx: free.width * 0.1, dy: free.height * 0.1).contains(p) { return }
            followed = true
            // Center the free band (not the whole screen) on the route.
            let offset = Double(c.insetTop - c.insetBottom) / 2 / height * t.h
            let target = MKMapRect(x: rect.midX - t.w / 2, y: rect.midY - t.h / 2 - offset, width: t.w, height: t.h)
            c.map.setVisibleMapRect(target, animated: animated)
        }

        private func routeRect() -> MKMapRect {
            parent.trail.reduce(MKMapRect.null) { $0.union(MKMapRect(origin: MKMapPoint(coord($1)), size: MKMapSize(width: 0, height: 0))) }
        }

        func fitAll() {
            guard let c = container, !parent.trail.isEmpty else { return }
            var rect = routeRect()
            let minSide = 500.0 * MKMapPointsPerMeterAtLatitude(parent.trail[0].lat)
            if rect.size.width < minSide { rect = rect.insetBy(dx: (rect.size.width - minSide) / 2, dy: 0) }
            if rect.size.height < minSide { rect = rect.insetBy(dx: 0, dy: (rect.size.height - minSide) / 2) }
            c.map.setVisibleMapRect(rect, edgePadding: UIEdgeInsets(top: c.insets.top + 24, left: 32, bottom: c.insets.bottom + 24, right: 32), animated: true)
        }
    }
}

/// Map + monito, positioned by frames (no Auto Layout for the web view).
final class RouteMapContainer: UIView, WKNavigationDelegate {
    static let monitoSize: CGFloat = 64   // pt; the page draws the figure with its feet at the bottom center

    let map = MKMapView(frame: .zero)
    private var web: WKWebView?
    private let tapZone = UIButton(type: .custom)
    private let dot = UIView(frame: CGRect(x: 0, y: 0, width: 16, height: 16))
    private var pageReady = false
    private var lastState: MonitoState?
    private var loadedDir: URL?
    var monitoLoaded: Bool { web != nil && loadedDir != nil }
    var onUserMoved: (() -> Void)?
    var onTapMonito: (() -> Void)? { didSet { tapZone.isHidden = onTapMonito == nil || !monitoEnabled } }
    var insetTop: CGFloat = 0, insetBottom: CGFloat = 0
    var monitoEnabled = false { didSet { web?.isHidden = !monitoEnabled || !pageReady; tapZone.isHidden = onTapMonito == nil || !monitoEnabled; dot.isHidden = !monitoEnabled || pageReady } }
    var insets: UIEdgeInsets { UIEdgeInsets(top: insetTop, left: 0, bottom: insetBottom, right: 0) }

    override init(frame: CGRect) {
        super.init(frame: frame)
        map.showsCompass = false
        map.pointOfInterestFilter = .excludingAll
        map.isRotateEnabled = false
        map.isPitchEnabled = false
        addSubview(map)
        // A pan or pinch by the person ends the follow mode.
        let pan = UIPanGestureRecognizer(target: self, action: #selector(touched)); pan.delegate = self
        let pinch = UIPinchGestureRecognizer(target: self, action: #selector(touched)); pinch.delegate = self
        map.addGestureRecognizer(pan); map.addGestureRecognizer(pinch)
        dot.layer.cornerRadius = 8
        dot.backgroundColor = UIColor(red: 0.32, green: 0.81, blue: 0.76, alpha: 1)
        dot.layer.borderColor = UIColor.white.cgColor; dot.layer.borderWidth = 2
        dot.isUserInteractionEnabled = false; dot.isHidden = true
        addSubview(dot)
        tapZone.frame = CGRect(x: 0, y: 0, width: Self.monitoSize, height: Self.monitoSize)
        tapZone.addTarget(self, action: #selector(tappedMonito), for: .touchUpInside)
        tapZone.isHidden = true
        addSubview(tapZone)
    }
    required init?(coder: NSCoder) { fatalError("init(coder:) is not used") }

    var onLayout: (() -> Void)?

    override func layoutSubviews() {
        super.layoutSubviews()
        map.frame = bounds
        if bounds.width > 0 && bounds.height > 0 { onLayout?() }
    }

    @objc private func touched(_ g: UIGestureRecognizer) { if g.state == .began { onUserMoved?() } }
    @objc private func tappedMonito() { onTapMonito?() }

    /// The page of the local package, loaded from disk only (never the network).
    func loadMonito(_ folder: MonitoFolder) {
        guard folder.isReady() else { return }
        pageReady = false
        if web == nil {
            let config = WKWebViewConfiguration()
            let w = WKWebView(frame: CGRect(x: 0, y: 0, width: Self.monitoSize, height: Self.monitoSize), configuration: config)   // explicit size, never intrinsic
            w.isOpaque = false
            w.backgroundColor = .clear
            w.scrollView.backgroundColor = .clear
            w.scrollView.isScrollEnabled = false
            w.scrollView.contentInsetAdjustmentBehavior = .never
            w.isUserInteractionEnabled = false   // taps belong to the layer above
            w.navigationDelegate = self
            w.isHidden = true
            insertSubview(w, belowSubview: tapZone)
            web = w
        }
        loadedDir = folder.dir
        web?.loadFileURL(folder.dir.appendingPathComponent(MonitoRules.htmlFile), allowingReadAccessTo: folder.dir)
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        pageReady = true
        web?.isHidden = !monitoEnabled
        dot.isHidden = true
        if let s = lastState { push(s, force: true) }
    }

    /// Nothing but the local package: any other navigation is cancelled.
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        decisionHandler(action.request.url?.isFileURL == true ? .allow : .cancel)
    }

    func setMonito(_ s: MonitoState) {
        if s != lastState { lastState = s; if pageReady { push(s, force: false) } }
    }

    private var pushed: MonitoState?
    private func push(_ s: MonitoState, force: Bool) {
        if !force && pushed == s { return }
        pushed = s
        var o: [String: Any] = ["pose": s.pose, "lado": s.side]
        if let z = s.zone { o["zona"] = z }
        guard let data = try? JSONSerialization.data(withJSONObject: o), let json = String(data: data, encoding: .utf8) else { return }
        web?.evaluateJavaScript("window.AhiMonito && AhiMonito.poner(\(json))", completionHandler: nil)
    }

    /// Feet at the runner's screen position.
    func placeMonito(at p: GpsPoint?) {
        guard let p else { return }
        let pt = map.convert(CLLocationCoordinate2D(latitude: p.lat, longitude: p.lon), toPointTo: self)
        let s = Self.monitoSize
        let frame = CGRect(x: pt.x - s / 2, y: pt.y - s, width: s, height: s)
        web?.frame = frame
        tapZone.frame = frame
        dot.center = pt
    }
}

extension RouteMapContainer: UIGestureRecognizerDelegate {
    func gestureRecognizer(_ g: UIGestureRecognizer, shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool { true }
}
