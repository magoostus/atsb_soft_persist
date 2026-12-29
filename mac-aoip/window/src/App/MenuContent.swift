// Copyright (c) 2026 Rieger Gergő and the ATSB contributors
// The menu of the menu bar icon: how things stand, On and Off, whether it stays when the app is quit, the window, Quit.
import SwiftUI

struct MenuContent: View {
    @Environment(ServiceModel.self) private var model
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        Text(model.summary.text)
        Divider()
        Button(model.facts.on ? "Turn Off" : "Turn On") { model.send(.on(!model.facts.on)) }
            .disabled(!model.usable)
        Toggle("Stay On without This App", isOn: Binding { model.facts.background } set: { model.send(.background($0)) })
            .disabled(!model.usable)
            .help("Also from the start of the Mac.")
        Button("Open Window") {
            openWindow(id: Visibility.windowID)
            NSApp.activate()
        }
        Divider()
        Button("Quit \(ATSBVSCApp.name)") { NSApp.terminate(nil) }
            .keyboardShortcut("q")
            .help(model.facts.background ? "The device stays on the network." : "The device leaves the network.")
    }
}
