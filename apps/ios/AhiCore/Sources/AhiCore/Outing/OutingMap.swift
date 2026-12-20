import Foundation

/// Pure helpers for the route drawing: pace colors (port of Android `MapaSalida.niveles`/`colorNivel`).
public enum OutingMap {
    public static let levelCount = 12
    public static let gap = -1
    static let slowPercentile = 0.10
    static let fastPercentile = 0.90
    static let speedSmoothing = 3   // segments of the moving average of the speed

    // diseno/tokens.json (dark): z1 -> accent -> gold (slow -> fast), and walk for the gaps.
    public static let colorSlow: UInt32 = 0x3987E5
    public static let colorMid: UInt32 = 0x52CFC2
    public static let colorFast: UInt32 = 0xFAB219
    public static let colorGap: UInt32 = 0x8A8882

    /// Value at fraction `f` (0..1) of the sorted array, linear interpolation.
    public static func percentile(_ sorted: [Double], _ f: Double) -> Double {
        if sorted.isEmpty { return 0 }
        let pos = min(max(f, 0), 1) * Double(sorted.count - 1)
        let i = Int(pos)
        let j = min(i + 1, sorted.count - 1)
        return sorted[i] + (sorted[j] - sorted[i]) * (pos - Double(i))
    }

    /// One level per segment between consecutive points: `gap` when it ends at a time of `gapEnds`, otherwise
    /// 0 (slowest) ..< `levelCount` (fastest), relative to this outing: smoothed speed scaled between its 10th and 90th percentile.
    public static func levels(_ points: [GpsPoint], gapEnds: Set<Int64> = []) -> [Int] {
        let n = points.count - 1
        if n <= 0 { return [] }
        var speed = [Double](repeating: 0, count: n)
        var isGap = [Bool](repeating: false, count: n)
        for i in 0..<n {
            let a = points[i], b = points[i + 1]
            let dt = b.tMs - a.tMs
            if gapEnds.contains(b.tMs) || dt <= 0 { isGap[i] = true; continue }
            speed[i] = Geo.distanceM(a.lat, a.lon, b.lat, b.lon) / (Double(dt) / 1000.0)
        }
        let r = speedSmoothing / 2
        var smooth = [Double](repeating: 0, count: n)
        var valid: [Double] = []
        for i in 0..<n where !isGap[i] {
            var s = 0.0, c = 0.0
            for j in max(0, i - r)...min(n - 1, i + r) where !isGap[j] { s += speed[j]; c += 1 }
            smooth[i] = s / c
            valid.append(smooth[i])
        }
        var out = [Int](repeating: gap, count: n)
        if valid.isEmpty { return out }
        let sorted = valid.sorted()
        let lo = percentile(sorted, slowPercentile)
        let hi = percentile(sorted, fastPercentile)
        let span = hi - lo
        for i in 0..<n where !isGap[i] {
            let f = span < 0.05 ? 0.5 : min(max((smooth[i] - lo) / span, 0), 1)
            out[i] = min(levelCount - 1, Int(f * Double(levelCount)))
        }
        return out
    }

    /// RGB of a level: slow blue -> brand teal -> fast gold.
    public static func color(level: Int) -> UInt32 {
        if level < 0 { return colorGap }
        let f = (Double(min(max(level, 0), levelCount - 1)) + 0.5) / Double(levelCount)
        return f < 0.5 ? mix(colorSlow, colorMid, f * 2) : mix(colorMid, colorFast, (f - 0.5) * 2)
    }

    private static func mix(_ a: UInt32, _ b: UInt32, _ t: Double) -> UInt32 {
        func channel(_ shift: UInt32) -> UInt32 {
            let x = Double((a >> shift) & 0xFF), y = Double((b >> shift) & 0xFF)
            return UInt32(min(max(Int(x + (y - x) * t), 0), 255))
        }
        return (channel(16) << 16) | (channel(8) << 8) | channel(0)
    }
}
