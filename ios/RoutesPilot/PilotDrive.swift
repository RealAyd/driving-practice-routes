import Combine
import MapboxMaps
import MapboxNavigationCore
import SwiftUI

struct RoutePreview: UIViewRepresentable {
    let model: PilotModel
    var preferences = NavigationPreferences.current
    final class Coordinator { var style: MapboxMaps.AnyCancelable? }
    func makeCoordinator() -> Coordinator { Coordinator() }
    func makeUIView(context: Context) -> NavigationMapView {
        let navigation = model.provider!.mapboxNavigation
        let map = NavigationMapView(
            location: navigation.navigation().locationMatching.map(\.enhancedLocation).eraseToAnyPublisher(),
            routeProgress: navigation.navigation().routeProgress.map(\.?.routeProgress).eraseToAnyPublisher(),
            routeRefreshing: navigation.navigation().routeRefreshing, predictiveCacheManager: nil)
        map.apply(preferences)
        let preferences = preferences
        context.coordinator.style = map.mapView.mapboxMap.onStyleLoaded.observe { [weak map] _ in
            map?.applyStandardConfiguration(preferences)
        }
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
    @EnvironmentObject private var data: AppData
    /// Plain-language state after a missed turn, shown above the next direction.
    private var recoveryNotice: String? {
        switch model.session?.phase {
        case .planning, .holding: return "Missed turn · finding a way back"
        case .connecting: return "Missed turn · rejoining your practice route"
        default: return nil
        }
    }
    var body: some View {
        ZStack {
            NativeDriveMap(model: model, preferences: data.preferences).ignoresSafeArea()
            VStack(spacing: 12) {
                VStack(alignment: .leading, spacing: 8) {
                    if model.session?.phase != .finished {
                        Text(model.distanceToTurn).font(.title2.bold())
                    }
                    if let notice = recoveryNotice {
                        Label(notice, systemImage: "arrow.uturn.forward.circle.fill")
                            .font(.caption.bold()).padding(.horizontal, 10).padding(.vertical, 5)
                            .background(Color.orange.opacity(0.9), in: Capsule()).foregroundStyle(.white)
                            .accessibilityIdentifier("recoveryNotice")
                    }
                    Text(model.instruction).font(.title3.weight(.semibold))
                        .accessibilityIdentifier("turnInstruction")
                    Text(model.status).font(.caption.weight(.medium))
                        .accessibilityIdentifier("routeRecoveryStatus")
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(20).background(.regularMaterial, in: RoundedRectangle(cornerRadius: 22))
                if let limit = model.speedLimitText, model.session?.phase != .finished {
                    HStack {
                        SpeedLimitSign(limit: limit, over: model.overSpeedLimit)
                        Spacer()
                    }
                }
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

struct SpeedLimitSign: View {
    let limit: String
    let over: Bool
    var body: some View {
        Text(limit).font(.title3.bold()).monospacedDigit().foregroundStyle(.black)
            .frame(width: 54, height: 54)
            .background(Circle().fill(.white))
            .overlay(Circle().stroke(Color.red, lineWidth: 6))
            .scaleEffect(over ? 1.12 : 1)
            .shadow(color: over ? .red.opacity(0.6) : .black.opacity(0.2), radius: over ? 8 : 3)
            .animation(.easeInOut(duration: 0.3), value: over)
            .accessibilityLabel(over ? "Speed limit \(limit). Check your speed." : "Speed limit \(limit)")
    }
}

struct NativeDriveMap: UIViewRepresentable {
    let model: PilotModel
    var preferences = NavigationPreferences.current
    final class Coordinator { var routes: AnyCancellable?; var style: MapboxMaps.AnyCancelable? }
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
        map.apply(preferences)
        let preferences = preferences
        context.coordinator.style = map.mapView.mapboxMap.onStyleLoaded.observe { [weak map] _ in
            map?.applyStandardConfiguration(preferences)
        }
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
