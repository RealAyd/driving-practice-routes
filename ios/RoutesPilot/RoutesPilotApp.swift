import SwiftUI

@main
struct RoutesPilotApp: App {
    var body: some Scene { WindowGroup { PilotSetupView() } }
}

struct PilotSetupView: View {
    @StateObject private var model = PilotModel()
    @State private var token = TokenStore.read() ?? ""
    @State private var simulation = true
    @State private var reviewed = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 24) {
                    Label("BRENTWOOD · NATIVE PILOT", systemImage: "location.north.circle.fill")
                        .font(.caption.bold()).tracking(1.4).foregroundStyle(.teal)
                    Text("One route.\nKeep your practice on track.")
                        .font(.system(size: 34, weight: .bold, design: .rounded))
                    Text("Warley Hill → Eagle Way")
                        .font(.title3.weight(.semibold))
                    Text("A short draft route for testing GPS, spoken directions and reconnection after a missed turn. Road conditions and the full route still need review.")
                        .foregroundStyle(.secondary)
                    VStack(alignment: .leading, spacing: 14) {
                        Text("Mapbox access").font(.headline)
                        SecureField("Public token beginning pk.", text: $token)
                            .textInputAutocapitalization(.never).autocorrectionDisabled()
                            .textFieldStyle(.roundedBorder)
                        Text("Use the public app token here. The DP 1 secret download token belongs in the build environment.")
                            .font(.caption).foregroundStyle(.secondary)
                    }.padding().background(.background, in: RoundedRectangle(cornerRadius: 20))
                    Picker("Test mode", selection: $simulation) {
                        Text("On-route demo").tag(true)
                        Text("Live GPS").tag(false)
                    }.pickerStyle(.segmented)
                    if simulation {
                        Text("The demo follows the original route automatically. It does not simulate a missed turn or verify recovery.")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                    if !simulation {
                        Text("You can prepare and review this route from anywhere. GPS practice starts only within 50 m of its Warley Hill start.")
                            .font(.caption).foregroundStyle(.secondary)
                        Text("The live test sends your location to Mapbox for navigation. Precise Location is required. Test audio and recovery with a supervising driver; the driver should not operate the phone.")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                    Button {
                        Task { await model.prepare(token: token, simulated: simulation) }
                    } label: {
                        HStack { Text(model.preparing ? "Preparing route…" : "Prepare practice route"); Spacer(); Image(systemName: "arrow.right") }
                            .font(.headline).padding()
                    }
                    .buttonStyle(.borderedProminent).tint(.teal)
                    .disabled(model.preparing)
                    Text(model.status).font(.subheadline).foregroundStyle(.secondary)
                        .accessibilityIdentifier("pilotStatus")
                    if model.ready {
                        RoutePreview(model: model).frame(height: 260).clipShape(RoundedRectangle(cornerRadius: 20))
                        if !simulation {
                            Toggle("I have reviewed this draft route with the supervising driver and am parked safely at the Warley Hill start.", isOn: $reviewed)
                                .font(.subheadline)
                        }
                        Button(simulation ? "Start on-route demo" : "Start GPS practice") { model.start() }
                            .buttonStyle(.borderedProminent).tint(.teal)
                            .disabled(!simulation && !reviewed)
                        Text("This is a fixed preview of the draft Brentwood route, not your current location. Review it before starting.")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                    if let evidence = model.evidenceURL {
                        ShareLink("Share test event report", item: evidence)
                        Text("The report contains event times, skipped route distances and checkpoint numbers. It excludes your token and GPS trace.")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                }.padding(24)
            }
            .background(Color(uiColor: .systemGroupedBackground))
            .navigationTitle(AppIdentity.displayName).navigationBarTitleDisplayMode(.inline)
        }
        .fullScreenCover(isPresented: $model.driving) { PilotDrive(model: model) }
        .onChange(of: token) { _ in model.invalidate() }
        .onChange(of: simulation) { _ in reviewed = false; model.invalidate() }
    }
}
