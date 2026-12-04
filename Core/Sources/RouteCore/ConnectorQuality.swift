import Foundation

/// How a legal connector would feel to a learner, not only whether it is legal.
///
/// A connector with no U-turn manoeuvre can still send the car round a
/// residential loop and back along the road it wrongly entered. That pattern is
/// measured here as `retracedMetres`: connector road driven in the opposite
/// direction within a carriageway's width of road the car (or the connector
/// itself) has already used. Driving part of the practice route backwards is
/// measured separately. Neither is a hard rejection, because on some roads a
/// loop is the only legal way back and pausing guidance would be worse; they
/// rank otherwise acceptable connectors instead.
public struct ConnectorAssessment: Equatable, Sendable {
    public let target: RecoveryTarget
    /// Where the car is on the connector when it is evaluated. A real car keeps
    /// moving while Mapbox calculates the connector.
    public let startAlong: Double
    public let lengthMetres: Double
    public let durationSeconds: Double
    public let retracedMetres: Double
    public let reversedPracticeMetres: Double
    /// Original practice route between the missed turn and the rejoin point.
    public let skippedPracticeMetres: Double

    /// Seconds-equivalent cost; lower is better. One retraced metre costs a
    /// quarter of a second, so a 200 m loop back along the wrong road loses to
    /// a forward connector up to 50 s longer. Skipping an extra 100 m of the
    /// practice route costs 10 s, so the nearest rejoin wins when the roads are
    /// otherwise similar. Reversing along the practice route costs most.
    public var score: Double {
        durationSeconds + 0.25 * retracedMetres + 0.5 * reversedPracticeMetres + 0.1 * skippedPracticeMetres
    }
}

public enum ConnectorQuality {
    /// Opposite-direction travel within this distance counts as the same road.
    public static let sameRoadMetres = 15.0
    public static let oppositeDegrees = 135.0
    static let spacing = 10.0

    /// Metres of `path` beyond `from` that run back along road already driven:
    /// either the recent `trail` of the car or an earlier part of `path` itself.
    public static func retracedMetres(_ path: Path, from: Double = 0, trail: [Point] = []) -> Double {
        let samples = path.samples(every: spacing)
        let trailSamples = Path(trail).samples(every: spacing)
        var total = 0.0
        for s in samples where s.along >= from {
            let opposite = { (e: PathSample) in
                e.point.distance(to: s.point) <= sameRoadMetres && angleDifference(e.bearing, s.bearing) >= oppositeDegrees
            }
            if samples.contains(where: { $0.along <= s.along - 40 && opposite($0) }) || trailSamples.contains(where: opposite) {
                total += spacing
            }
        }
        return total
    }

    /// Metres of `path` beyond `from` driven against the practice route's direction.
    public static func reversedMetres(_ path: Path, from: Double = 0, against legs: [Path]) -> Double {
        var total = 0.0
        for s in path.samples(every: spacing) where s.along >= from {
            if legs.contains(where: { leg in
                leg.project(s.point).map { $0.distance <= 12 && angleDifference($0.bearing, s.bearing) >= oppositeDegrees } == true
            }) { total += spacing }
        }
        return total
    }
}

public struct PathSample: Equatable, Sendable {
    public let point: Point
    public let bearing: Double
    public let along: Double
}

extension Path {
    /// Positions every `spacing` metres with the local direction of travel.
    public func samples(every spacing: Double) -> [PathSample] {
        guard points.count > 1, length > 0, spacing > 0 else { return [] }
        var result: [PathSample] = []
        var i = 0
        var d = 0.0
        while d <= length {
            // Duplicate points have no direction; step past them.
            while i < points.count - 2 && (offsets[i + 1] < d || offsets[i + 1] - offsets[i] < 0.01) { i += 1 }
            let a = points[i], b = points[i + 1]
            let span = offsets[i + 1] - offsets[i]
            let t = span > 0.01 ? min(1, max(0, (d - offsets[i]) / span)) : 0
            result.append(PathSample(point: Point(a.latitude + (b.latitude - a.latitude) * t,
                                                  a.longitude + (b.longitude - a.longitude) * t),
                                     bearing: a.bearing(to: b), along: d))
            d += spacing
        }
        return result
    }
}
