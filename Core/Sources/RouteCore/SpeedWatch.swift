import Foundation

/// Speed-limit reminder. It tolerates brief excursions and speedometer error:
/// it alerts only when clearly over the posted limit for three seconds, and
/// repeats no more than every 30 seconds.
public struct SpeedWatch: Sendable {
    public private(set) var over = false
    private var overSince: TimeInterval?
    private var lastAlert: TimeInterval?
    public init() {}

    /// Speeds in metres per second. Returns true when a reminder should be given.
    public mutating func update(speed: Double, limit: Double?, time: TimeInterval) -> Bool {
        guard let limit, limit > 0, speed.isFinite, speed >= 0 else { over = false; overSince = nil; return false }
        // 10% plus 2 mph (0.894 m/s) above the limit.
        over = speed > limit * 1.1 + 0.894
        guard over else { overSince = nil; return false }
        if overSince == nil { overSince = time }
        guard time - overSince! >= 3, lastAlert.map({ time - $0 >= 30 }) ?? true else { return false }
        lastAlert = time
        return true
    }
}
