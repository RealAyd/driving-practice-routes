import Foundation

public struct Fix: Sendable {
    public let point: Point
    public let time: TimeInterval
    public let accuracy: Double
    public let course: Double?
    public let speed: Double
    public init(point: Point, time: TimeInterval, accuracy: Double, course: Double?, speed: Double) {
        self.point = point; self.time = time; self.accuracy = accuracy; self.course = course; self.speed = speed
    }
    public func usable(now: TimeInterval) -> Bool {
        accuracy >= 0 && accuracy <= 25 && time <= now + 2 && now - time <= 8
            && point.latitude.isFinite && point.longitude.isFinite
            && abs(point.latitude) <= 90 && abs(point.longitude) <= 180 && speed.isFinite
    }
}

public struct RecoveryTarget: Equatable, Sendable {
    /// Resume this leg of the immutable original Mapbox NavigationRoutes.
    public let leg: Int
    public let point: Point
    public let heading: Double
}

public struct SkippedSection: Codable, Equatable, Sendable {
    public let fromMetres: Double
    public let toMetres: Double
}

public enum Phase: Equatable, Sendable {
    case following
    case planning
    case connecting(RecoveryTarget)
    case holding
    case finished
    case stopped
}

public enum SessionEvent: Equatable, Sendable {
    case none, poorGPS, needsRecovery, legAdvanced(Int), rejoined(Int), finished
}

public struct PracticeSession: Sendable {
    /// Never rewritten by recovery or live traffic recalculation.
    public let original: [Path]
    public let legOffsets: [Double]
    public private(set) var phase: Phase = .following
    public private(set) var leg = 0
    public private(set) var along = 0.0
    public private(set) var skipped: [SkippedSection] = []
    public private(set) var visitedLegs: Set<Int> = []
    public private(set) var connector: Path?
    public private(set) var connectorAlong = 0.0
    private var lastTime: TimeInterval?
    private var deviationSince: TimeInterval?
    private var deviationCount = 0
    private var rejoinCount = 0
    private var recoveryStart = 0.0
    /// Recent positions since the car left the route, in memory only, so a
    /// connector that sends it back along the same road can be recognised.
    /// Never stored or exported.
    private var trail: [Point] = []

    public var total: Double { (legOffsets.last ?? 0) + (original.last?.length ?? 0) }
    public var progress: Double { legOffsets[leg] + along }

    public init(legs: [Path]) throws {
        guard !legs.isEmpty, legs.allSatisfy({ $0.length > 10 && $0.points.count > 1 }),
              legs.flatMap(\.points).allSatisfy({ $0.latitude.isFinite && $0.longitude.isFinite }) else {
            throw SessionError.invalidRoute
        }
        for i in 1..<legs.count {
            guard legs[i-1].points.last!.distance(to: legs[i].points[0]) < 3 else { throw SessionError.invalidRoute }
        }
        original = legs
        var offsets = [0.0]
        for p in legs.dropLast() { offsets.append(offsets.last! + p.length) }
        legOffsets = offsets
    }

    /// Only raw, recent, accurate fixes may update practice progress.
    public mutating func update(_ fix: Fix, now: TimeInterval, offRoute: Bool = false) -> SessionEvent {
        guard phase != .finished && phase != .stopped else { return .none }
        guard fix.usable(now: now) else { resetEvidence(); return .poorGPS }
        if let t = lastTime, fix.time <= t { return .none }
        // After a long GPS gap, reacquire locally; never infer a large jump.
        let dt = min(5, max(0, fix.time - (lastTime ?? fix.time)))
        lastTime = fix.time
        if phase != .following || deviationCount > 0 { remember(fix.point) }
        switch phase {
        case .planning, .holding: return .none
        case .connecting(let target):
            guard let connector else { return .none }
            let p = connector.project(fix.point, window: max(0, connectorAlong - 35)...min(connector.length, connectorAlong + max(90, dt * 35)))
            let onConnector = p.map { $0.distance <= 30 && directionMatches(fix, $0.bearing, tolerance: 90) } ?? false
            if onConnector, let p { connectorAlong = max(connectorAlong, p.along) }
            let nearEnd = connector.length - connectorAlong <= 40
            let moving = fix.speed >= 2 && fix.course != nil
            // Physical arrival at the rejoin point near the end of the connector.
            // Correct heading prevents a nearby opposite carriageway from counting.
            let atTarget = nearEnd && moving && fix.point.distance(to: target.point) <= 22
                && angleDifference(fix.course!, target.heading) <= 50
            // Already driving the start of the original target leg in its direction,
            // after completing the connector or by the driver's own legal route.
            // A fast car may have only one fix inside the 22 m arrival circle.
            let resumeLeg = original[target.leg]
            let resumed = resumeLeg.project(fix.point, window: 0...min(resumeLeg.length, 150))
            let onTargetLeg = (nearEnd || !onConnector) && moving && resumed.map {
                $0.distance <= 20 && angleDifference(fix.course!, $0.bearing) <= 45
            } == true
            // Rejoin evidence outranks SDK off-route, which is measured against the
            // connector and is expected once the car drives beyond its destination.
            if atTarget || onTargetLeg {
                clearDeviation()
                rejoinCount += 1
                guard rejoinCount >= 2 else { return .none }
                let end = legOffsets[target.leg]
                if end > recoveryStart { skipped.append(.init(fromMetres: recoveryStart, toMetres: end)) }
                leg = target.leg
                along = resumed.map { $0.distance <= 20 ? $0.along : 0 } ?? 0
                self.connector = nil; connectorAlong = 0; phase = .following; resetEvidence(); trail = []
                return .rejoined(leg)
            }
            rejoinCount = 0
            if offRoute || !onConnector { return recordDeviation(fix) }
            clearDeviation()
            return .none
        case .following:
            if offRoute { return recordDeviation(fix) }
            let path = original[leg]
            let p = path.project(fix.point, window: max(0, along - 35)...min(path.length, along + max(90, dt * 35)))
            if let p, p.distance <= 30, directionMatches(fix, p.bearing, tolerance: 100) {
                along = max(along, p.along); clearDeviation(); trail = []
                if path.length - along < 18 && fix.point.distance(to: path.points.last!) < 22 {
                    visitedLegs.insert(leg)
                    if leg == original.count - 1 { phase = .finished; return .finished }
                    leg += 1; along = 0
                    return .legAdvanced(leg)
                }
                return .none
            }
            return recordDeviation(fix)
        case .finished, .stopped: return .none
        }
    }

    private func directionMatches(_ fix: Fix, _ bearing: Double, tolerance: Double) -> Bool {
        guard fix.speed >= 3, let course = fix.course, course >= 0 else { return true }
        return angleDifference(course, bearing) <= tolerance
    }
    private mutating func clearDeviation() { deviationSince = nil; deviationCount = 0 }
    private mutating func resetEvidence() { clearDeviation(); rejoinCount = 0 }
    private mutating func remember(_ point: Point) {
        if let last = trail.last, last.distance(to: point) < 3 { return }
        trail.append(point)
        if trail.count > 90 { trail.removeFirst(trail.count - 90) }
    }
    private mutating func recordDeviation(_ fix: Fix) -> SessionEvent {
        if deviationCount == 0 { remember(fix.point) }
        if deviationSince == nil { deviationSince = fix.time }
        deviationCount += 1
        if deviationCount >= 3 && fix.time - deviationSince! >= 5 {
            if case .following = phase { recoveryStart = progress }
            phase = .planning; connector = nil; connectorAlong = 0; resetEvidence()
            return .needsRecovery
        }
        return .none
    }

    /// Forward leg boundaries only; retain at least 200 m of the original route.
    /// A missed turn on the final leg deliberately has no shortcut to the finish.
    public func recoveryTargets() -> [RecoveryTarget] {
        guard phase == .planning || phase == .holding else { return [] }
        return original.indices.filter {
            $0 > leg && legOffsets[$0] - progress >= 100 && total - legOffsets[$0] >= 200
        }.prefix(3).map {
            let path = original[$0]
            let headingPoint = path.points.first(where: { path.points[0].distance(to: $0) >= 15 }) ?? path.points.last!
            return RecoveryTarget(leg: $0, point: path.points[0], heading: path.points[0].bearing(to: headingPoint))
        }
    }

    /// The routing service must supply legal driving geometry. These checks reject
    /// stale fixes, excessive endpoint snapping, reverse approaches and U-turns.
    ///
    /// A real car keeps driving while the connector is calculated, so the car
    /// need not still be at the connector's first point: it must be on the
    /// connector's opening stretch, in its direction of travel. (Requiring the
    /// first point within 30 m rejected every connector once request latency
    /// times speed exceeded 30 m, about 2 s at 30 mph.) Returns nil, without
    /// changing the session, when the connector is unacceptable.
    public func assessConnector(_ path: Path, target: RecoveryTarget, from fix: Fix,
                                now: TimeInterval, duration: Double, containsUTurn: Bool) -> ConnectorAssessment? {
        guard phase == .planning, recoveryTargets().contains(target), fix.usable(now: now),
              duration > 0, duration <= 1200, !containsUTurn, path.length >= 30,
              let last = path.points.last, last.distance(to: target.point) <= 15,
              let approach = path.points.reversed().first(where: { $0.distance(to: last) >= 15 }),
              angleDifference(approach.bearing(to: last), target.heading) <= 50,
              let here = path.project(fix.point, window: 0...min(path.length, Self.connectorJoinWindow)),
              here.distance <= 30, path.length - here.along >= 30 else { return nil }
        if fix.speed >= 3, let course = fix.course, angleDifference(course, here.bearing) > 60 { return nil }
        let remaining = max(0, duration * (path.length - here.along) / path.length)
        return ConnectorAssessment(
            target: target, startAlong: here.along, lengthMetres: path.length - here.along,
            durationSeconds: remaining,
            retracedMetres: ConnectorQuality.retracedMetres(path, from: here.along, trail: trail),
            reversedPracticeMetres: ConnectorQuality.reversedMetres(path, from: here.along, against: original),
            skippedPracticeMetres: max(0, legOffsets[target.leg] - recoveryStart))
    }
    /// How far along a connector a moving car may have travelled before it is accepted.
    public static let connectorJoinWindow = 250.0

    public mutating func acceptConnector(_ path: Path, target: RecoveryTarget, from fix: Fix,
                                         now: TimeInterval, duration: Double, containsUTurn: Bool) -> Bool {
        guard let assessment = assessConnector(path, target: target, from: fix, now: now,
                                               duration: duration, containsUTurn: containsUTurn) else { return false }
        // Track from the car's actual position; original geometry/progress is retained.
        connector = path; connectorAlong = assessment.startAlong; phase = .connecting(target); resetEvidence()
        return true
    }
    public mutating func hold() { phase = .holding; connector = nil; resetEvidence() }
    public mutating func retryRecovery() { if phase == .holding { phase = .planning } }
    public mutating func stop() { phase = .stopped; connector = nil; resetEvidence() }
}

public enum SessionError: Error { case invalidRoute }
