import SwiftUI

@main
struct RoutesPilotApp: App {
    var body: some Scene { WindowGroup { PilotSetupView() } }
}

struct PilotSetupView: View {
    @StateObject private var model = PilotModel()
    @State private var token = TokenStore.read() ?? ""
    @State private var testMode = 0 // 0: on-route demo, 1: missed-turn rehearsal, 2: live GPS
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
                    Picker("Test mode", selection: $testMode) {
                        Text("On-route demo").tag(0)
                        Text("Missed-turn test").tag(1)
                        Text("Live GPS").tag(2)
                    }.pickerStyle(.segmented)
                    if testMode == 0 {
                        Text("The on-route demo cannot test missed-turn recovery.")
                            .font(.caption).foregroundStyle(.secondary)
                    } else if testMode == 1 {
                        Text("The automatic rehearsal starts on Brook Street, is guided to the Warley Hill start, takes a mapped Woodman Road wrong turn, requests a Mapbox road connector, rejoins the original route and completes its remaining sections. Physical GPS and speech still require real-road verification.")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                    if testMode == 2 {
                        Text("You can start from where you are. If you are away from the Warley Hill start, the app first guides you there; that drive is not part of practice. Practice begins automatically when you reach the start heading south.")
                            .font(.caption).foregroundStyle(.secondary)
                        Text("The live test sends your location to Mapbox for navigation. Precise Location is required. Test audio and recovery with a supervising driver; the driver should not operate the phone.")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                    Button {
                        Task { await model.prepare(token: token, simulated: testMode != 2, rehearsal: testMode == 1) }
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
                        if testMode == 2 {
                            Toggle("I have reviewed this draft route with the supervising driver and we are parked safely.", isOn: $reviewed)
                                .font(.subheadline)
                        }
                        Button(testMode == 0 ? "Start on-route demo" : testMode == 1 ? "Start synthetic missed-turn test" : "Start GPS practice") { model.start() }
                            .buttonStyle(.borderedProminent).tint(.teal)
                            .disabled(testMode == 2 && !reviewed)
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
        .onChange(of: testMode) { _ in reviewed = false; model.invalidate() }
        .task {
            if ProcessInfo.processInfo.arguments.contains("--recovery-check") {
                await model.automaticRecoveryCheck(token: ProcessInfo.processInfo.environment["PILOT_AUTOMATION_TOKEN"] ?? "")
            }
        }
    }
}
