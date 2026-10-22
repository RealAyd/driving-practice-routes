import XCTest
@testable import RouteCore

final class CatalogueTests: XCTestCase {
    func centre(_ id: String, _ name: String, _ lat: Double, _ lon: Double, postcode: String = "CM14 5JN") -> TestCentre {
        TestCentre(id: id, name: name, address: "1 High Street", postcode: postcode, latitude: lat, longitude: lon, locationNote: nil)
    }
    func route(_ id: String, _ centre: String) -> CatalogueRoute {
        CatalogueRoute(id: id, centreId: centre, name: id, summary: "", resource: id, status: "draft", rehearsal: false)
    }
    func catalogue() throws -> Catalogue {
        try Catalogue(centres: [centre("brentwood", "Brentwood", 51.6105, 0.2969),
                                centre("basildon", "Basildon", 51.5800, 0.4900, postcode: "SS14 3JS")],
                      routes: [route("a", "brentwood"), route("b", "brentwood"), route("c", "basildon")])
    }

    func testBundledCatalogueDecodesAndReferencesItsRouteSeed() throws {
        let url = URL(fileURLWithPath: #filePath).deletingLastPathComponent()
            .appendingPathComponent("../../../ios/RoutesPilot/Resources/catalogue.json").standardized
        let catalogue = try JSONDecoder().decode(Catalogue.self, from: Data(contentsOf: url))
        XCTAssertFalse(catalogue.centres.isEmpty)
        for route in catalogue.routes {
            let seed = url.deletingLastPathComponent().appendingPathComponent(route.resource + ".json")
            XCTAssertTrue(FileManager.default.fileExists(atPath: seed.path), route.resource)
            XCTAssertFalse(route.fieldVerified, "no route has been field verified yet")
            XCTAssertFalse(route.testOnly, "test-only candidates must never be committed to the app catalogue")
        }
    }
    func testStatusLabels() {
        let approved = CatalogueRoute(id: "g", centreId: "c", name: "g", summary: "", resource: "g", status: "approved_not_field_verified", rehearsal: false)
        XCTAssertTrue(approved.approved); XCTAssertFalse(approved.fieldVerified); XCTAssertFalse(approved.testOnly)
        let test = CatalogueRoute(id: "t", centreId: "c", name: "t", summary: "", resource: "t", status: "candidate_test_only", rehearsal: false)
        XCTAssertTrue(test.testOnly); XCTAssertFalse(test.approved)
    }
    func testInvalidCatalogueIsRejected() {
        XCTAssertThrowsError(try Catalogue(centres: [centre("x", "X", 51, 0)], routes: [route("r", "missing")]))
        XCTAssertThrowsError(try Catalogue(centres: [centre("x", "X", 51, 0), centre("x", "Y", 52, 0)], routes: []))
    }
    func testSearchAndNearestOrdering() throws {
        let c = try catalogue()
        let nearBasildon = Point(51.58, 0.48)
        XCTAssertEqual(c.centres(matching: "", near: nearBasildon).map(\.centre.id), ["basildon", "brentwood"])
        XCTAssertEqual(c.centres(matching: "", near: nil).map(\.centre.id), ["basildon", "brentwood"])
        XCTAssertEqual(c.centres(matching: "cm145jn", near: nil).map(\.centre.id), ["brentwood"])
        XCTAssertEqual(c.centres(matching: "BRENT", near: nil).first?.metres, nil)
        XCTAssertEqual(c.centres(matching: "nowhere", near: nil).count, 0)
    }
    func testRouteArrowsStayWithinCentre() throws {
        let c = try catalogue()
        let a = c.routes[0], b = c.routes[1]
        XCTAssertEqual(c.route(after: a, offset: 1), b)
        XCTAssertNil(c.route(after: b, offset: 1))
        XCTAssertNil(c.route(after: a, offset: -1))
    }
    func testHistoryCountsAttemptsCompletionsAndSkips() {
        var h = PracticeHistory()
        let day = Date(timeIntervalSince1970: 1_800_000_000)
        h.log(routeId: "a", finished: false, skippedSections: 0, at: day)
        h.log(routeId: "a", finished: true, skippedSections: 1, at: day.addingTimeInterval(60))
        XCTAssertEqual(h.record(for: "a").attempts, 2)
        XCTAssertEqual(h.record(for: "a").completions, 1)
        XCTAssertEqual(h.record(for: "a").lastSkippedSections, 1)
        XCTAssertEqual(h.record(for: "a").lastDriven, day.addingTimeInterval(60))
        XCTAssertEqual(h.record(for: "b"), RouteRecord())
        h.reset(); XCTAssertEqual(h.record(for: "a").attempts, 0)
    }
    func testDistanceUnits() {
        XCTAssertEqual(DistanceUnits.miles.turnDistance(91.44), "100 yards")
        XCTAssertEqual(DistanceUnits.miles.turnDistance(804.672), "0.5 miles")
        XCTAssertEqual(DistanceUnits.kilometres.turnDistance(347), "350 m")
        XCTAssertEqual(DistanceUnits.kilometres.turnDistance(2500), "2.5 km")
        XCTAssertEqual(DistanceUnits.miles.length(9817), "6.1 mi")
        XCTAssertEqual(DistanceUnits.kilometres.length(9817), "9.8 km")
        XCTAssertEqual(DistanceUnits.miles.turnDistance(.nan), "")
    }
}
