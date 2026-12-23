import SwiftUI

struct MenuView: View {
    @EnvironmentObject private var data: AppData
    @State private var confirmClear = false
    @State private var showSettings = UISnapshot.value("open") == "settings"
    @State private var showAccount = UISnapshot.value("open") == "account"

    private var version: String {
        let info = Bundle.main.infoDictionary
        return "Version \(info?["CFBundleShortVersionString"] as? String ?? "?") (\(info?["CFBundleVersion"] as? String ?? "?"))"
    }

    var body: some View {
        NavigationStack {
            List {
                Section("Account") { AccountRow() }
                Section("Navigation") {
                    NavigationLink { NavigationSettingsView() } label: {
                        Label("Navigation settings", systemImage: "gearshape")
                    }
                }
                Section("Learn") {
                    NavigationLink { HowItWorksView() } label: {
                        Label("If you miss a turn", systemImage: "arrow.triangle.turn.up.right.diamond")
                    }
                    NavigationLink { YourDataView() } label: {
                        Label("Your data and location", systemImage: "hand.raised")
                    }
                }
                Section("Practice") {
                    Button(role: .destructive) { confirmClear = true } label: {
                        Label("Clear practice history", systemImage: "trash")
                    }
                }
                Section {
                    NavigationLink { PilotTestingView() } label: {
                        Label("Test modes and diagnostics", systemImage: "wrench.and.screwdriver")
                    }
                } header: {
                    Text("Pilot testing")
                } footer: {
                    Text("Simulated drives and the missed-turn rehearsal for TestFlight testers. Simulations never count towards your practice history.")
                }
                Section {
                    Text(version).font(.footnote).foregroundStyle(.secondary)
                    Text("Maps and directions © Mapbox © OpenStreetMap contributors.").font(.footnote).foregroundStyle(.secondary)
                }
            }
            .navigationTitle("Menu")
            .navigationDestination(isPresented: $showSettings) { NavigationSettingsView() }
            .navigationDestination(isPresented: $showAccount) { AccountView() }
            .confirmationDialog("Clear practice history?", isPresented: $confirmClear, titleVisibility: .visible) {
                Button("Clear history", role: .destructive) { data.resetHistory() }
            } message: {
                Text("This removes completed and skipped-section records from this iPhone.")
            }
        }
    }
}

struct HowItWorksView: View {
    var body: some View {
        List {
            Section {
                Text("If you miss a turn, the app keeps your practice route instead of sending you straight to the end.")
                Label("It waits until you have clearly left the route, so a brief wobble does not count.", systemImage: "1.circle")
                Label("It asks Mapbox for a legal road connection to a point further along your original route, avoiding U-turns.", systemImage: "2.circle")
                Label("It guides you along that connection, then back onto the original route.", systemImage: "3.circle")
                Label("You finish the rest of the route. The section you missed is recorded as skipped.", systemImage: "4.circle")
            }
            Section {
                Text("Away from the start? Tap Navigate anyway: the app guides you to the start first, and that drive is not part of practice.")
            }
            Section {
                Text("Follow road signs and your supervising driver at all times. Directions can be wrong when roads change.")
                    .foregroundStyle(.secondary)
            }
        }
        .navigationTitle("If you miss a turn")
    }
}

struct YourDataView: View {
    var body: some View {
        List {
            Section("While navigating") {
                Text("Your location is sent to Mapbox to provide maps, directions and speed limits. Precise Location is needed for reliable guidance.")
            }
            Section("On this iPhone") {
                Text("Practice history (which routes you completed and any sections skipped) is stored only on this iPhone. You can clear it from the Menu.")
                Text("Test event reports you choose to share contain event times and section numbers, not your GPS trace.")
            }
            Section {
                Text("If you sign in with Apple or Google, your name, email (if you share them) and account ID are kept only on this iPhone. Nothing is sent to a Driving Practice server in this version.").foregroundStyle(.secondary)
            }
        }
        .navigationTitle("Your data")
    }
}
