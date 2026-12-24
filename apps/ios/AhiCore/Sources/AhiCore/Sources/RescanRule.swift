import Foundation

/// The one rule for «the server asks to read the last days again» (docs/PLAN_PAUSAS.md phase 4). Two messengers carry the
/// order, both ending here: the upload answer (`releer`) and the version check (`GET /api/app/version`).
public enum RescanRule {
    /// True when the order is new: the id is stored and the next read goes back `days` days, never later than a rescan
    /// already pending. The workouts are fetched by their own dates (HealthKit has no modification date), so ones that were
    /// never modified are found too.
    @discardableResult
    public static func apply(_ store: SyncStore, _ request: RescanRequest, now: Date) -> Bool {
        if let seen = store.rescanId, request.id <= seen { return false }
        store.rescanId = request.id
        guard request.days > 0 else { return false }
        let from = now.addingTimeInterval(-Double(request.days) * 86400)
        store.rescanSince = min(store.rescanSince ?? from, from)
        store.sleepRescanSince = min(store.sleepRescanSince ?? from, from)
        return true
    }

    /// The version answer's `releer`, obeyed only while connected (a token exists): a phone that is not connected stores
    /// nothing, so a later first connection still just takes the server's id. True = a run should start now.
    public static func fromVersionBody(_ store: SyncStore, _ body: Data, now: Date) -> Bool {
        guard store.connected, store.token != nil,
              let json = (try? JSONSerialization.jsonObject(with: body)) as? [String: Any],
              let request = AppAPI.rescanRequest(json) else { return false }
        return apply(store, request, now: now)
    }
}
