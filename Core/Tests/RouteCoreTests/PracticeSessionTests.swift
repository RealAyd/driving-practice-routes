import XCTest
@testable import RouteCore

final class PracticeSessionTests: XCTestCase {
    // Equatorial synthetic geometry, metres approximately equal to longitude units / scale.
    func p(_ x: Double, _ y: Double = 0) -> Point { Point(y / 111_195, x / 111_195) }
    func fix(_ x: Double, _ y: Double = 0, t: Double, accuracy: Double = 5, course: Double? = 90, speed: Double = 10) -> Fix {
        Fix(point: p(x, y), time: t, accuracy: accuracy, course: course, speed: speed)
    }
    func session() throws -> PracticeSession {
        try PracticeSession(legs: [Path([p(0), p(300)]), Path([p(300), p(600)]), Path([p(600), p(900)]), Path([p(900), p(1200)])])
    }
    func deviate(_ s: inout PracticeSession, start: Double = 10) {
        _ = s.update(fix(30, 100, t: start), now: start)
        _ = s.update(fix(50, 110, t: start + 3), now: start + 3)
        XCTAssertEqual(s.update(fix(70, 120, t: start + 6), now: start + 6), .needsRecovery)
    }
    func testSegmentProjectionAndWindowAtLoop() {
        let path = Path([p(0), p(300), p(300, 100), p(0, 100), p(0)])
        XCTAssertLessThan(path.project(p(0), window: 0...90)!.along, 1)
        XCTAssertGreaterThan(path.project(p(0), window: 710...path.length)!.along, 790)
        XCTAssertEqual(angleDifference(355, 5), 10)
    }
    func testBadGPSCannotAdvanceOrTriggerRecovery() throws {
        var s = try session()
        for t in 1...10 { XCTAssertEqual(s.update(fix(500, 200, t: Double(t), accuracy: 80), now: Double(t)), .poorGPS) }
        XCTAssertEqual(s.progress, 0); XCTAssertEqual(s.phase, .following)
        XCTAssertEqual(s.update(fix(100, t: 1), now: 20), .poorGPS)
        XCTAssertEqual(s.update(fix(100, t: 30), now: 20), .poorGPS)
    }
    func testSingleGPSJumpDoesNotSkipLeg() throws {
        var s = try session()
        _ = s.update(fix(10, t: 1), now: 1)
        _ = s.update(fix(500, t: 2), now: 2)
        XCTAssertLessThan(s.progress, 100); XCTAssertEqual(s.leg, 0)
        _ = s.update(fix(20, t: 3), now: 3)
        XCTAssertEqual(s.phase, .following)
    }
    func testDuplicateFixDoesNotCountAsRepeatedDeviation() throws {
        var s = try session()
        for _ in 1...10 { _ = s.update(fix(20, 150, t: 10), now: 10) }
        XCTAssertEqual(s.phase, .following)
    }
    func testMissedTurnHasOnlyForwardTargetsWithRouteRemaining() throws {
        var s = try session(); deviate(&s)
        XCTAssertEqual(s.recoveryTargets().map(\.leg), [1, 2, 3])
        XCTAssertTrue(s.recoveryTargets().allSatisfy { $0.leg > s.leg })
    }
    func testConnectorRejectsUTurnReverseApproachAndStaleOrigin() throws {
        var s = try session(); deviate(&s)
        let target = s.recoveryTargets()[0], f = fix(70, 120, t: 16)
        let good = Path([p(70, 120), p(200, 120), p(260), p(300)])
        XCTAssertFalse(s.acceptConnector(good, target: target, from: f, now: 16, duration: 100, containsUTurn: true))
        XCTAssertFalse(s.acceptConnector(Path([p(70, 120), p(350), p(300)]), target: target, from: f, now: 16, duration: 100, containsUTurn: false))
        XCTAssertFalse(s.acceptConnector(good, target: target, from: f, now: 40, duration: 100, containsUTurn: false))
        XCTAssertEqual(s.phase, .planning)
    }
    func testRejoinResumesExactOriginalAndRecordsSkippedDistance() throws {
        var s = try session()
        let before = s.original
        _ = s.update(fix(30, t: 1), now: 1)
        deviate(&s)
        let target = s.recoveryTargets()[0]
        let path = Path([p(70, 120), p(200, 120), p(260), p(300)])
        XCTAssertTrue(s.acceptConnector(path, target: target, from: fix(70, 120, t: 16), now: 16, duration: 90, containsUTurn: false))
        _ = s.update(fix(140, 120, t: 19), now: 19)
        _ = s.update(fix(210, 100, t: 22), now: 22)
        _ = s.update(fix(260, t: 25), now: 25)
        _ = s.update(fix(285, t: 28), now: 28)
        XCTAssertEqual(s.update(fix(295, t: 30), now: 30), .rejoined(1))
        XCTAssertEqual(s.original, before)
        XCTAssertEqual(s.leg, 1)
        XCTAssertEqual(s.skipped.count, 1)
        XCTAssertEqual(s.skipped[0].fromMetres, 30, accuracy: 1)
        XCTAssertEqual(s.skipped[0].toMetres, 300, accuracy: 1)
        XCTAssertFalse(s.visitedLegs.contains(0))
    }
    func testOppositeCarriagewayDoesNotRejoin() throws {
        var s = try session(); deviate(&s)
        let target = s.recoveryTargets()[0]
        XCTAssertTrue(s.acceptConnector(Path([p(70, 120), p(200, 120), p(260), p(300)]), target: target,
                                       from: fix(70, 120, t: 16), now: 16, duration: 90, containsUTurn: false))
        for (i, x) in [140.0, 210, 260, 285, 295].enumerated() {
            let y = x < 250 ? 120.0 : 0
            _ = s.update(fix(x, y, t: 20 + Double(i) * 3, course: 270), now: 20 + Double(i) * 3)
        }
        XCTAssertEqual(s.leg, 0); XCTAssertTrue(s.skipped.isEmpty)
    }
    func testNoForwardRouteNearFinishHoldsInsteadOfShortcut() throws {
        var s = try PracticeSession(legs: [Path([p(0), p(300)])])
        deviate(&s)
        XCTAssertTrue(s.recoveryTargets().isEmpty)
        s.hold(); XCTAssertEqual(s.phase, .holding)
        XCTAssertEqual(s.update(fix(300, t: 30), now: 30), .none)
        XCTAssertTrue(s.visitedLegs.isEmpty)
    }
    func testNormalProgressAndCompletionRequireEveryLeg() throws {
        var s = try session()
        for x in stride(from: 0, through: 1200, by: 50) {
            _ = s.update(fix(Double(x), t: Double(x) / 10 + 1), now: Double(x) / 10 + 1)
        }
        XCTAssertEqual(s.phase, .finished)
        XCTAssertEqual(s.visitedLegs, Set([0, 1, 2, 3])); XCTAssertTrue(s.skipped.isEmpty)
    }
    func testInterruptedGPSResetsDeviationEvidence() throws {
        var s = try session()
        _ = s.update(fix(30, 100, t: 10), now: 10)
        _ = s.update(fix(40, 100, t: 13, accuracy: 100), now: 13)
        _ = s.update(fix(50, 100, t: 16), now: 16)
        XCTAssertEqual(s.phase, .following)
    }
    // Being on some part of the original route is not sufficient: the active
    // leg and its heading/progress window determine whether this is on-route.
    func testWrongDirectionAtSameRoadCanCountAsDeviation() throws {
        var s = try session()
        _ = s.update(fix(30, t: 1), now: 1)
        _ = s.update(fix(60, t: 4), now: 4)
        _ = s.update(fix(90, t: 7), now: 7)
        // 180-degree opposite heading is not a valid traversal even at zero
        // metres of global separation from the road centreline.
        XCTAssertEqual(s.update(fix(90, t: 10, course: 270), now: 10), .none)
        XCTAssertEqual(s.update(fix(90, t: 13, course: 270), now: 13), .none)
        XCTAssertEqual(s.update(fix(90, t: 16, course: 270), now: 16), .needsRecovery)
        XCTAssertEqual(s.phase, .planning)
    }
    func testSDKDetectsParallelRoadWithinGeometryTolerance() throws {
        var s = try session()
        _ = s.update(fix(10, 12, t: 10), now: 10, offRoute: true)
        _ = s.update(fix(20, 12, t: 13), now: 13, offRoute: true)
        XCTAssertEqual(s.update(fix(30, 12, t: 16), now: 16, offRoute: true), .needsRecovery)
        XCTAssertEqual(s.progress, 0)
    }
    func acceptStandardConnector(_ s: inout PracticeSession) -> RecoveryTarget {
        let target = s.recoveryTargets()[0]
        XCTAssertTrue(s.acceptConnector(Path([p(70, 120), p(200, 120), p(260), p(300)]), target: target,
                                       from: fix(70, 120, t: 16), now: 16, duration: 90, containsUTurn: false))
        return target
    }
    // Regression: a quicker car with ordinary GPS scatter may produce only one
    // fix inside the 22 m rejoin circle. Once it is driving the original leg it
    // must rejoin, not be treated as a fresh deviation and re-routed further on.
    func testFastDriverPastRejoinPointResumesOriginalLeg() throws {
        var s = try session(); deviate(&s)
        _ = acceptStandardConnector(&s)
        var events: [SessionEvent] = []
        let trace: [(Double, Double, Double, Double)] = [
            (140, 120, 19, 90), (210, 100, 22, 153), (255, 10, 25, 153), (276, 0, 26, 90),
            (296, 14, 27, 90), (324, 10, 28, 90), (344, 4, 29, 90), (364, 0, 30, 90), (384, 0, 31, 90)]
        for (x, y, t, course) in trace {
            events.append(s.update(fix(x, y, t: t, course: course, speed: 20), now: t))
        }
        XCTAssertTrue(events.contains(.rejoined(1)), "\(events)")
        XCTAssertFalse(events.contains(.needsRecovery))
        XCTAssertEqual(s.leg, 1); XCTAssertEqual(s.phase, .following)
        XCTAssertGreaterThan(s.along, 50, "progress continues from the matched position on the original leg")
        XCTAssertEqual(s.skipped.count, 1)
    }
    // Regression: the SDK reports off-route against the connector once the car
    // drives beyond the connector's destination. That must not erase rejoin evidence.
    func testSDKOffRouteAtConnectorEndDoesNotBlockRejoin() throws {
        var s = try session(); deviate(&s)
        _ = acceptStandardConnector(&s)
        _ = s.update(fix(140, 120, t: 19), now: 19)
        _ = s.update(fix(210, 100, t: 22), now: 22)
        _ = s.update(fix(260, t: 25), now: 25)
        XCTAssertEqual(s.update(fix(290, t: 28), now: 28, offRoute: true), .none)
        XCTAssertEqual(s.update(fix(310, t: 30), now: 30, offRoute: true), .rejoined(1))
        XCTAssertEqual(s.leg, 1)
    }
    // Regression: a driver who ignores the connector but legally reaches the
    // original route ahead resumes it there instead of being sent elsewhere.
    func testDriverReachingTargetLegByOwnRouteRejoins() throws {
        var s = try session(); deviate(&s)
        _ = acceptStandardConnector(&s)
        XCTAssertEqual(s.update(fix(150, 60, t: 19, course: 120), now: 19), .none)
        XCTAssertEqual(s.update(fix(310, t: 22), now: 22), .none)
        XCTAssertEqual(s.update(fix(340, t: 25), now: 25), .rejoined(1))
        XCTAssertEqual(s.along, 40, accuracy: 2)
    }
    // Rejoining by original-leg match still requires the leg's driving direction
    // and a moving vehicle with a valid course.
    func testTargetLegMatchRequiresDirectionAndCourse() throws {
        var s = try session(); deviate(&s)
        _ = acceptStandardConnector(&s)
        _ = s.update(fix(150, 60, t: 19, course: 120), now: 19)
        XCTAssertEqual(s.update(fix(340, t: 20, course: 270), now: 20), .none)
        XCTAssertEqual(s.update(fix(320, t: 21, course: nil), now: 21), .none)
        XCTAssertEqual(s.update(fix(330, t: 25, course: 90, speed: 0.5), now: 25), .needsRecovery)
        XCTAssertEqual(s.leg, 0); XCTAssertTrue(s.skipped.isEmpty)
    }
    func testSecondDeviationDuringConnectorPreservesOriginalHistory() throws {
        var s = try session(); deviate(&s)
        let original = s.original
        let target = s.recoveryTargets()[0]
        XCTAssertTrue(s.acceptConnector(Path([p(70, 120), p(200, 120), p(260), p(300)]), target: target,
                                       from: fix(70, 120, t: 16), now: 16, duration: 90, containsUTurn: false))
        _ = s.update(fix(90, 200, t: 20), now: 20)
        _ = s.update(fix(110, 210, t: 23), now: 23)
        XCTAssertEqual(s.update(fix(130, 220, t: 26), now: 26), .needsRecovery)
        XCTAssertEqual(s.phase, .planning)
        XCTAssertEqual(s.original, original)
        XCTAssertTrue(s.skipped.isEmpty)
        XCTAssertEqual(s.recoveryTargets().first?.leg, 1)
    }

    // Regression: a real car keeps moving while Mapbox calculates the
    // connector. At 13 m/s a 2.7 s request puts it 35 m beyond the request
    // origin; the connector must still be accepted from where the car now is.
    func testMovingCarIsAcceptedPartWayAlongConnector() throws {
        var s = try session(); deviate(&s)
        let target = s.recoveryTargets()[0]
        let path = Path([p(70, 120), p(200, 120), p(260), p(300)])
        let moved = fix(105, 120, t: 18.7, course: 90, speed: 13)
        XCTAssertNotNil(s.assessConnector(path, target: target, from: moved, now: 18.7, duration: 90, containsUTurn: false))
        XCTAssertTrue(s.acceptConnector(path, target: target, from: moved, now: 18.7, duration: 90, containsUTurn: false))
        XCTAssertEqual(s.connectorAlong, 35, accuracy: 1)
        XCTAssertEqual(s.update(fix(150, 120, t: 22), now: 22), .none)
        _ = s.update(fix(210, 100, t: 25), now: 25)
        _ = s.update(fix(260, t: 28), now: 28)
        _ = s.update(fix(285, t: 30), now: 30)
        XCTAssertEqual(s.update(fix(295, t: 31), now: 31), .rejoined(1))
    }
    func testConnectorRejectedWhenCarIsNotOnItsOpeningStretch() throws {
        var s = try session(); deviate(&s)
        let target = s.recoveryTargets()[0]
        let path = Path([p(70, 120), p(200, 120), p(260), p(300)])
        // Heading the other way along the same road.
        XCTAssertNil(s.assessConnector(path, target: target, from: fix(105, 120, t: 18, course: 270, speed: 13),
                                       now: 18, duration: 90, containsUTurn: false))
        // Already on a different road.
        XCTAssertNil(s.assessConnector(path, target: target, from: fix(110, 200, t: 18, course: 0, speed: 13),
                                       now: 18, duration: 90, containsUTurn: false))
        XCTAssertEqual(s.phase, .planning, "assessment never changes the session")
        XCTAssertNil(s.connector)
    }
    // A legal connector with no U-turn can still loop round and drive back
    // along the road the learner wrongly entered. It must rank below a forward
    // connector even when Mapbox lists it first.
    func testLoopBackAlongWrongRoadRanksBelowForwardConnector() throws {
        var s = try session(); deviate(&s)
        let target = s.recoveryTargets()[0]
        let car = fix(70, 120, t: 16)
        let forward = Path([p(70, 120), p(200, 120), p(260), p(300)])
        let loop = Path([p(70, 120), p(250, 120), p(250, 200), p(200, 200), p(200, 125),
                         p(20, 125), p(20, 0), p(300)])
        let f = try XCTUnwrap(s.assessConnector(forward, target: target, from: car, now: 16, duration: forward.length / 10, containsUTurn: false))
        let l = try XCTUnwrap(s.assessConnector(loop, target: target, from: car, now: 16, duration: loop.length / 10, containsUTurn: false))
        XCTAssertEqual(f.retracedMetres, 0)
        XCTAssertGreaterThan(l.retracedMetres, 120, "back along the wrong road")
        XCTAssertLessThan(f.score, l.score)
        XCTAssertEqual(f.skippedPracticeMetres, l.skippedPracticeMetres)
        XCTAssertEqual(f.reversedPracticeMetres, 0)
    }
    // Retrace is only counted against the opposite direction: a long straight
    // road and a crossing road are not retracing.
    func testRetraceIgnoresSameDirectionAndCrossings() {
        let straight = Path([p(0), p(500)])
        XCTAssertEqual(ConnectorQuality.retracedMetres(straight, trail: [p(-100), p(0)]), 0)
        let cross = Path([p(0, -100), p(0, 100)])
        XCTAssertLessThanOrEqual(ConnectorQuality.retracedMetres(cross, trail: [p(-100), p(100)]), 10)
        let back = Path([p(100), p(0)])
        XCTAssertGreaterThanOrEqual(ConnectorQuality.retracedMetres(back, trail: [p(0), p(100)]), 90)
    }
    func testReversedPracticeMetres() throws {
        let legs = [Path([p(0), p(300)]), Path([p(300), p(600)])]
        XCTAssertEqual(ConnectorQuality.reversedMetres(Path([p(500), p(350)]), against: legs), 160, accuracy: 10)
        XCTAssertEqual(ConnectorQuality.reversedMetres(Path([p(350), p(500)]), against: legs), 0)
    }
    func testSamplesSkipDuplicatePoints() {
        let samples = Path([p(0), p(0), p(0, 50)]).samples(every: 10)
        XCTAssertEqual(samples.count, 5, "0, 10, 20, 30 and 40 m of a 50 m path")
        XCTAssertTrue(samples.allSatisfy { angleDifference($0.bearing, 0) < 1 })
    }
}
