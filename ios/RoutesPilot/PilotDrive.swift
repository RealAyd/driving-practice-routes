import Combine
import MapboxMaps
import MapboxNavigationCore
import SwiftUI

struct RoutePreview: UIViewRepresentable {
    let model: PilotModel
    func makeUIView(context: Context) -> NavigationMapView {
        let navigation = model.provider!.mapboxNavigation
        let map = NavigationMapView(
            location: navigation.navigation().locationMatching.map(\.enhancedLocation).eraseToAnyPublisher(),
            routeProgress: navigation.navigation().routeProgress.map(\.?.routeProgress).eraseToAnyPublisher(),
            routeRefreshing: navigation.navigation().routeRefreshing, predictiveCacheManager: nil)
        if let routes = model.originalRoutes {
            map.showcase(routes)
            // The SwiftUI preview can be created before it has a usable frame.
            // Keep the camera on Brentwood even if fitting the route ran too early.
            if let start = routes.waypoints.first?.coordinate {
                map.mapView.mapboxMap.setCamera(to: CameraOptions(center: start, zoom: 13))
            }
        }
        return map
    }
    func updateUIView(_ uiView: NavigationMapView, context: Context) {}
}

struct PilotDrive: View {
    @ObservedObject var model: PilotModel
    var body: some View {
        ZStack {
            NativeDriveMap(model: model).ignoresSafeArea()
            VStack(spacing: 12) {
                VStack(alignment: .leading, spacing: 8) {
                    if model.session?.phase != .finished {
                        Text(model.distanceToTurn).font(.title2.bold())
                    }
                    Text(model.instruction).font(.title3.weight(.semibold))
                        .accessibilityIdentifier("turnInstruction")
                    Text(model.status).font(.caption.weight(.medium))
                        .accessibilityIdentifier("routeRecoveryStatus")
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(20).background(.regularMaterial, in: RoundedRectangle(cornerRadius: 22))
                Spacer()
                if model.rehearsalIsActive {
                    Text(model.recoveryMilestones).font(.caption).padding(10)
                        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 12))
                        .accessibilityIdentifier("recoveryMilestones")
                }
                Button { model.stop() } label: {
                    Label(model.session?.phase == .finished ? "View test report" : "End practice",
                          systemImage: model.session?.phase == .finished ? "doc.text" : "stop.circle.fill")
                        .font(.headline).frame(maxWidth: .infinity).padding(16)
                }
                .buttonStyle(.borderedProminent).tint(.teal)
                .accessibilityIdentifier(model.session?.phase == .finished ? "viewTestReport" : "endPractice")
            }.padding(16)
        }
        .interactiveDismissDisabled()
    }
}

struct NativeDriveMap: UIViewRepresentable {
    let model: PilotModel
    final class Coordinator { var routes: AnyCancellable? }
    func makeCoordinator() -> Coordinator { Coordinator() }
    func makeUIView(context: Context) -> NavigationMapView {
        let navigation = model.provider!.mapboxNavigation
        let map = NavigationMapView(
            location: navigation.navigation().locationMatching.map(\.enhancedLocation).eraseToAnyPublisher(),
            routeProgress: navigation.navigation().routeProgress.map(\.?.routeProgress).eraseToAnyPublisher(),
            routeRefreshing: navigation.navigation().routeRefreshing, predictiveCacheManager: nil)
        map.routeLineTracksTraversal = true
        // Keep Mapbox attribution and its information button above our bottom control.
        map.mapView.ornaments.options.logo.margins = .init(x: 8, y: 100)
        map.mapView.ornaments.options.attributionButton.margins = .init(x: 8, y: 100)
        map.navigationCamera.viewportPadding = .init(top: 180, left: 20, bottom: 130, right: 20)
        if let routes = navigation.tripSession().currentNavigationRoutes { map.show(routes, routeAnnotationKinds: []) }
        map.navigationCamera.update(cameraState: .following)
        context.coordinator.routes = navigation.tripSession().navigationRoutes.receive(on: DispatchQueue.main)
            .sink { [weak map] routes in
                if let routes { map?.show(routes, routeAnnotationKinds: []) }
                else { map?.removeRoutes() }
            }
        return map
    }
    func updateUIView(_ uiView: NavigationMapView, context: Context) {}
}
