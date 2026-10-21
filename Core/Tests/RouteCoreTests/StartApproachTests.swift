import XCTest
@testable import RouteCore

final class StartApproachTests: XCTestCase {
    // Equatorial synthetic geometry: the first leg runs east from x = 0.
    func p(_ x: Double, _ y: Double = 0) -> Point { Point(y / 111_195, x / 111_195) }
    func fix(_ x: Double, _ y: Double = 0, t: Double, course: Double? = 90, speed: Double = 10, accuracy: Double = 5) -> Fix {
        Fix(point: p(x, y), time: t, accuracy: accuracy, course: course, speed: speed)
    }
    func approach() -> StartApproach { StartApproach(firstLeg: Path([p(0), p(300)])) }

    func testParkedAtStartNeedsNoApproach() {
        let a = approach()
        XCTAssertEqual(a.heading, 90, accuracy: 0.5)
        XCTAssertFalse(a.needsApproach(from: fix(-30, 10, t: 1)))
        XCTAssertTrue(a.needsApproach(from: fix(-1500, 300, t: 1)))
    }
    func testArrivalInRouteDirectionBeginsPractice() {
        var a = approach()
        XCTAssertEqual(a.update(fix(-200, 0, t: 1), now: 1), .none)
        XCTAssertEqual(a.update(fix(-14, 0, t: 2), now: 2), .none)
        XCTAssertEqual(a.update(fix(0, 0, t: 3), now: 3), .arrived)
    }
    func testArrivingFromSideRoadCountsOnceOnFirstLeg() {
        var a = approach()
        // Turning out of a road from the south: not yet in the route direction.
        XCTAssertEqual(a.update(fix(0, -14, t: 1, course: 0), now: 1), .none)
        XCTAssertEqual(a.update(fix(14, 0, t: 2), now: 2), .none)
        XCTAssertEqual(a.update(fix(28, 0, t: 3), now: 3), .arrived)
    }
    func testOppositeDirectionParkedOrBadGPSNeverBeginsPractice() {
        var a = approach()
        for t in 1...5 { XCTAssertEqual(a.update(fix(20, 0, t: Double(t), course: 270), now: Double(t)), .none) }
        for t in 6...10 { XCTAssertEqual(a.update(fix(5, 0, t: Double(t), speed: 0), now: Double(t)), .none) }
        for t in 11...15 { XCTAssertEqual(a.update(fix(5, 0, t: Double(t), accuracy: 60), now: Double(t)), .none) }
        XCTAssertEqual(a.update(fix(10, 0, t: 16, course: nil), now: 16), .none)
    }
    func testBeyondOpeningSectionDoesNotStartMidRoute() {
        var a = approach()
        XCTAssertEqual(a.update(fix(200, 0, t: 1), now: 1), .none)
        XCTAssertEqual(a.update(fix(220, 0, t: 2), now: 2), .none)
    }
    func testSustainedOffRouteRequestsNewApproachRoute() {
        var a = approach()
        XCTAssertEqual(a.update(fix(-900, 200, t: 1), now: 1, offRoute: true), .none)
        XCTAssertEqual(a.update(fix(-890, 210, t: 4), now: 4, offRoute: true), .none)
        XCTAssertEqual(a.update(fix(-880, 220, t: 7), now: 7, offRoute: true), .needsRoute)
        XCTAssertEqual(a.update(fix(-870, 230, t: 8), now: 8, offRoute: true), .none)
        XCTAssertEqual(a.update(fix(-860, 240, t: 9), now: 9, offRoute: false), .none)
    }
    func testApproachRouteMustArriveForwardWithoutUTurn() {
        let a = approach(), f = fix(-800, 400, t: 10)
        let good = Path([p(-800, 400), p(-200, 400), p(-200, 0), p(0, 0)])
        XCTAssertTrue(a.accepts(good, from: f, now: 10, duration: 200, containsUTurn: false))
        XCTAssertFalse(a.accepts(good, from: f, now: 10, duration: 200, containsUTurn: true))
        XCTAssertFalse(a.accepts(Path([p(-800, 400), p(300, 400), p(300, 0), p(0, 0)]), from: f, now: 10, duration: 200, containsUTurn: false))
        XCTAssertFalse(a.accepts(Path([p(-800, 400), p(-200, 400), p(-200, 0), p(-60, 0)]), from: f, now: 10, duration: 200, containsUTurn: false))
        XCTAssertFalse(a.accepts(good, from: f, now: 30, duration: 200, containsUTurn: false))
        XCTAssertFalse(a.accepts(good, from: f, now: 10, duration: 4000, containsUTurn: false))
    }
}
