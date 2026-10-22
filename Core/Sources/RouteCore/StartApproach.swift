import Foundation

public enum ApproachEvent: Equatable, Sendable {
    case none, arrived, needsRoute
}

/// Guidance from wherever the learner is to the start of the practice route.
/// The drive there is never practice: it records no progress and skips nothing.
public struct StartApproach: Sendable {
    public let start: Point
    public let heading: Double
    public let firstLeg: Path
    /// Parked this close to the start, practice begins without an approach.
    public static let directStartMetres = 50.0
    /// Refuse to plan an approach from further away than a local drive.
    public static let maximumApproachMetres = 25_000.0
    private var arrivals = 0
    private var lastTime: TimeInterval?
    private var offRouteSince: TimeInterval?
    private var offRouteCount = 0

    public init(firstLeg: Path) {
        self.firstLeg = firstLeg
        start = firstLeg.points[0]
        let headingPoint = firstLeg.points.first(where: { firstLeg.points[0].distance(to: $0) >= 15 }) ?? firstLeg.points.last!
        heading = start.bearing(to: headingPoint)
    }

    public func needsApproach(from fix: Fix) -> Bool {
        fix.point.distance(to: start) >= Self.directStartMetres
    }

    /// The routing service must deliver the car onto the start in the route's
    /// driving direction, from the car's current position, without a U-turn.
    public func accepts(_ path: Path, from fix: Fix, now: TimeInterval, duration: Double, containsUTurn: Bool) -> Bool {
        guard fix.usable(now: now), duration > 0, duration <= 3600, !containsUTurn, path.length >= 30,
              let first = path.points.first, let last = path.points.last,
              first.distance(to: fix.point) <= 50, last.distance(to: start) <= 25,
              let approach = path.points.reversed().first(where: { $0.distance(to: last) >= 15 }),
              angleDifference(approach.bearing(to: last), heading) <= 50 else { return false }
        return true
    }

    /// Practice may begin after two consecutive moving fixes either at the start
    /// or on the opening 120 m of the first leg, each in its driving direction.
    /// This works with or without a guided approach route.
    public mutating func update(_ fix: Fix, now: TimeInterval, offRoute: Bool = false) -> ApproachEvent {
        guard fix.usable(now: now) else { arrivals = 0; clearOffRoute(); return .none }
        if let t = lastTime, fix.time <= t { return .none }
        lastTime = fix.time
        guard fix.speed >= 2, let course = fix.course else { arrivals = 0; return .none }
        let atStart = fix.point.distance(to: start) <= 25 && angleDifference(course, heading) <= 50
        let onLeg = firstLeg.project(fix.point, window: 0...min(firstLeg.length, 120)).map {
            $0.distance <= 20 && angleDifference(course, $0.bearing) <= 45
        } == true
        if atStart || onLeg {
            clearOffRoute()
            arrivals += 1
            return arrivals >= 2 ? .arrived : .none
        }
        arrivals = 0
        guard offRoute else { clearOffRoute(); return .none }
        if offRouteSince == nil { offRouteSince = fix.time }
        offRouteCount += 1
        guard offRouteCount >= 3, fix.time - offRouteSince! >= 5 else { return .none }
        clearOffRoute()
        return .needsRoute
    }

    private mutating func clearOffRoute() { offRouteSince = nil; offRouteCount = 0 }
}
