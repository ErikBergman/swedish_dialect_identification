import SwiftUI

// The main actor controls the tap. The serial queue owns all worker operations.
private final class ListeningSession: @unchecked Sendable {
    let tap = SystemAudioTap()
    let worker = ModelWorker()
    let queue = DispatchQueue(label: "dialects.model", qos: .userInitiated)
}

@MainActor
private final class Listener: ObservableObject {
    @Published private(set) var status = "Redo att lyssna"
    @Published private(set) var scores: [String: Double]?
    @Published private(set) var updated: Date?
    @Published private(set) var isActive = false
    private var session: ListeningSession?

    func start() {
        guard session == nil else { return }
        let session = ListeningSession()
        self.session = session
        isActive = true
        status = "Läser in modellen …"
        session.queue.async {
            do {
                try session.worker.start()
                DispatchQueue.main.async { self.startTap(session) }
            } catch {
                DispatchQueue.main.async { self.fail(error, session) }
            }
        }
    }

    private func startTap(_ session: ListeningSession) {
        guard self.session === session else { return }
        do {
            try session.tap.start { [weak self, weak session] audio, rate, slot in
                guard let session else { return }
                session.queue.async {
                    defer { slot.signal() }
                    do {
                        let result = try session.worker.predict(audio, at: rate)
                        DispatchQueue.main.async { [weak self] in
                            guard let self, self.session === session else { return }
                            self.scores = result
                            self.updated = result == nil ? nil : .now
                            self.status = result == nil ? "Lyssnar · för låg ljudnivå" : "Lyssnar"
                        }
                    } catch {
                        DispatchQueue.main.async { [weak self] in self?.fail(error, session) }
                    }
                }
            }
            status = "Lyssnar · väntar på första ljudfönstret"
        } catch {
            fail(error, session)
        }
    }

    private func fail(_ error: Error, _ session: ListeningSession) {
        guard self.session === session else { return }
        stop()
        status = error.localizedDescription
    }

    func stop() {
        guard let session else { return }
        self.session = nil
        session.tap.stop()
        session.queue.async { session.worker.close() }
        isActive = false
        status = "Lyssningen är stoppad"
        scores = nil
        updated = nil
    }
}

private struct ListenerView: View {
    @StateObject private var listener = Listener()

    private var topClass: String? {
        guard let scores = listener.scores else { return nil }
        return ModelWorker.classes.max { scores[$0, default: 0] < scores[$1, default: 0] }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            HStack {
                Label("Systemljud", systemImage: "speaker.wave.2")
                    .font(.headline)
                Spacer()
                Button(listener.isActive ? "Stopp" : "Start") {
                    if listener.isActive { listener.stop() } else { listener.start() }
                }
                .buttonStyle(.borderedProminent)
            }

            Text(listener.status)
                .font(.callout)
                .foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)

            VStack(alignment: .leading, spacing: 8) {
                Text("Modellens gissning")
                    .font(.subheadline)
                Text(topClass ?? "—")
                    .font(.system(size: 36, weight: .semibold))
                    .accessibilityIdentifier("prediction")
                if let updated = listener.updated {
                    Text("Senast analyserat \(updated.formatted(date: .omitted, time: .standard))")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
            }

            Grid(alignment: .leading, horizontalSpacing: 14, verticalSpacing: 8) {
                ForEach(ModelWorker.classes, id: \.self) { label in
                    let score = listener.scores?[label]
                    GridRow {
                        Text(label)
                        ProgressView(value: score ?? 0)
                            .tint(topClass == label ? Color.accentColor : Color.secondary)
                            .accessibilityHidden(true)
                        Text(score.map { $0.formatted(.percent.precision(.fractionLength(0))) } ?? "—")
                            .monospacedDigit()
                            .gridColumnAlignment(.trailing)
                    }
                    .accessibilityElement(children: .combine)
                }
            }

            Divider()
            Text("Spela tydligt svenskt tal. Modellen gissar bland fyra områden var tionde sekund. Staplarna visar modellens poäng.")
                .font(.caption)
                .foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
        }
        .padding(24)
        .frame(width: 420)
        .onDisappear { listener.stop() }
    }
}

private struct DialectApp: App {
    var body: some Scene {
        Window("Dialektlyssnaren", id: "dialect-listener") {
            ListenerView()
        }
        .windowResizability(.contentSize)
    }
}

@main
enum DialectListener {
    static func main() {
        // A crashed model worker should produce a UI error rather than kill the app on write.
        signal(SIGPIPE, SIG_IGN)
        guard CommandLine.arguments.contains("--self-test") else {
            DialectApp.main()
            return
        }
        do {
            let worker = ModelWorker()
            defer { worker.close() }
            try worker.start()
            let rate: UInt32 = 48000
            let samples = (0 ..< Int(rate) * 10).map { Float(0.1 * sin(Double($0) * 0.1)) }
            guard try worker.predict(Data(count: samples.count * 4), at: rate) == nil,
                  let scores = try worker.predict(samples.withUnsafeBytes { Data($0) }, at: rate),
                  Set(scores.keys) == Set(ModelWorker.classes),
                  abs(scores.values.reduce(0, +) - 1) < 1e-6 else {
                throw AudioTapError("Självtestet fick oväntade svar från modellen.")
            }
            print("Självtest klart: tystnad och fyra modellpoäng via den lokala ljudkanalen.")
        } catch {
            FileHandle.standardError.write(Data("\(error.localizedDescription)\n".utf8))
            exit(1)
        }
    }
}
