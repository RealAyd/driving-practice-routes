import Foundation

public struct Point: Codable, Equatable, Sendable {
    public let latitude: Double
    public let longitude: Double
    public init(_ latitude: Double, _ longitude: Double) {
        self.latitude = latitude; self.longitude = longitude
    }
    public func distance(to other: Point) -> Double {
        let r = Double.pi / 180
        let a = pow(sin((other.latitude - latitude) * r / 2), 2)
            + cos(latitude * r) * cos(other.latitude * r)
            * pow(sin((other.longitude - longitude) * r / 2), 2)
        return 6_371_000 * 2 * asin(min(1, sqrt(a)))
    }
    public func bearing(to other: Point) -> Double {
        let r = Double.pi / 180, dl = (other.longitude - longitude) * r
        let y = sin(dl) * cos(other.latitude * r)
        let x = cos(latitude * r) * sin(other.latitude * r)
            - sin(latitude * r) * cos(other.latitude * r) * cos(dl)
        return (atan2(y, x) / r + 360).truncatingRemainder(dividingBy: 360)
    }
}

public func angleDifference(_ a: Double, _ b: Double) -> Double {
    let d = abs(a - b).truncatingRemainder(dividingBy: 360)
    return min(d, 360 - d)
}

public struct Projection: Equatable, Sendable {
    public let distance: Double
    public let along: Double
    public let bearing: Double
}

public struct Path: Equatable, Sendable {
    public let points: [Point]
    public let offsets: [Double]
    public var length: Double { offsets.last ?? 0 }
    public init(_ points: [Point]) {
        self.points = points
        var offsets = [0.0]
        if points.count > 1 {
            for i in 1..<points.count { offsets.append(offsets.last! + points[i-1].distance(to: points[i])) }
        }
        self.offsets = points.isEmpty ? [] : offsets
    }
    /// Projection only searches the permitted distance window. This prevents an
    /// intersection or loop from teleporting progress to a later part of a route.
    public func project(_ point: Point, window: ClosedRange<Double>? = nil) -> Projection? {
        guard points.count > 1 else { return nil }
        let limit = window ?? 0...length
        var best: Projection?
        let scaleY = 111_195.0, scaleX = 111_195 * cos(point.latitude * .pi / 180)
        for i in 0..<(points.count - 1) {
            let len = offsets[i+1] - offsets[i]
            guard len > 0.01, offsets[i+1] >= limit.lowerBound, offsets[i] <= limit.upperBound else { continue }
            let a = points[i], b = points[i+1]
            let ax = (a.longitude - point.longitude) * scaleX, ay = (a.latitude - point.latitude) * scaleY
            let bx = (b.longitude - point.longitude) * scaleX, by = (b.latitude - point.latitude) * scaleY
            let dx = bx - ax, dy = by - ay
            let minT = max(0, (limit.lowerBound - offsets[i]) / len)
            let maxT = min(1, (limit.upperBound - offsets[i]) / len)
            guard minT <= maxT else { continue }
            let t = min(maxT, max(minT, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
            let p = Projection(distance: hypot(ax + t * dx, ay + t * dy), along: offsets[i] + t * len,
                               bearing: a.bearing(to: b))
            if best == nil || p.distance < best!.distance { best = p }
        }
        return best
    }
}
