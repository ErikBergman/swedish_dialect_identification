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
    @Published private(set) var assessment: ModelAssessment?
    @Published private(set) var updated: Date?
    @Published private(set) var isActive = false
    private var session: ListeningSession?

    func start(noiseSuppression: Bool) {
        guard session == nil else { return }
        let session = ListeningSession()
        self.session = session
        isActive = true
        assessment = nil
        updated = nil
        status = "Läser in Klang-modellen …"
        session.queue.async {
            do {
                let timing = try session.worker.start(noiseSuppression: noiseSuppression)
                DispatchQueue.main.async {
                    self.startTap(session, blockSeconds: timing.blockSeconds, requiredBlocks: timing.requiredBlocks)
                }
            } catch {
                DispatchQueue.main.async { self.fail(error, session) }
            }
        }
    }

    private func startTap(_ session: ListeningSession, blockSeconds: Int, requiredBlocks: Int) {
        guard self.session === session else { return }
        do {
            try session.tap.start(blockSeconds: blockSeconds) { [weak self, weak session] audio, rate, slot in
                guard let session else { return }
                session.queue.async {
                    defer { slot.signal() }
                    do {
                        let result = try session.worker.predict(audio, at: rate)
                        DispatchQueue.main.async { [weak self] in
                            guard let self, self.session === session else { return }
                            self.receive(result, blockSeconds: blockSeconds, requiredBlocks: requiredBlocks)
                        }
                    } catch {
                        DispatchQueue.main.async { [weak self] in self?.fail(error, session) }
                    }
                }
            }
            status = "Lyssnar · samlar underlag (0/\(requiredBlocks * blockSeconds) s)"
        } catch {
            fail(error, session)
        }
    }

    func receive(_ result: ModelReply, blockSeconds: Int, requiredBlocks: Int) {
        if let newAssessment = result.assessment {
            assessment = newAssessment
            updated = .now
            status = "Lyssnar"
        } else {
            let collected = (result.collectedWindows ?? 0) * blockSeconds
            let required = requiredBlocks * blockSeconds
            status = "Lyssnar · \(collected)/\(required) s underlag"
            if result.lowSignal == true { status += " · låg ljudnivå" }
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
    }
}

private struct ListenerView: View {
    @StateObject private var listener = Listener()
    @State private var noiseSuppression = false

    private var nearestTown: String? {
        guard let distances = listener.assessment?.distancesKm else { return nil }
        return ModelWorker.towns.min { distances[$0, default: .infinity] < distances[$1, default: .infinity] }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            HStack {
                Label("Systemljud · Klang", systemImage: "speaker.wave.2")
                    .font(.headline)
                Spacer()
                Button(listener.isActive ? "Stopp" : "Start") {
                    if listener.isActive {
                        listener.stop()
                    } else {
                        listener.start(noiseSuppression: noiseSuppression)
                    }
                }
                .buttonStyle(.borderedProminent)
            }

            Toggle("Brusreducering", isOn: $noiseSuppression)
                .toggleStyle(.checkbox)
                .disabled(listener.isActive)

            Text(listener.status)
                .font(.callout)
                .foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)

            VStack(alignment: .leading, spacing: 8) {
                Text("Närmast av de fyra orterna")
                    .font(.subheadline)
                Text(nearestTown ?? "—")
                    .font(.system(size: 36, weight: .semibold))
                    .accessibilityIdentifier("prediction")
                if let point = listener.assessment {
                    let format = FloatingPointFormatStyle<Double>.number.precision(.fractionLength(2))
                    Text("Uppskattad punkt  \(point.latitude.formatted(format))°, \(point.longitude.formatted(format))°")
                        .font(.callout)
                }
                if let updated = listener.updated {
                    Text("Senast analyserat \(updated.formatted(date: .omitted, time: .standard))")
                        .font(.caption)
                        .foregroundStyle(.secondary)
                }
            }

            VStack(alignment: .leading, spacing: 8) {
                Text("Avstånd från den uppskattade punkten")
                    .font(.subheadline)
                let distances = listener.assessment?.distancesKm ?? [:]
                let scale = max(1, distances.values.max() ?? 0)
                Grid(alignment: .leading, horizontalSpacing: 14, verticalSpacing: 8) {
                    ForEach(ModelWorker.towns, id: \.self) { label in
                        let distance = distances[label]
                        GridRow {
                            Text(label)
                            ProgressView(value: distance ?? 0, total: scale)
                                .tint(nearestTown == label ? Color.accentColor : Color.secondary)
                                .accessibilityHidden(true)
                            Text(distance.map { "\($0.formatted(.number.precision(.fractionLength(0)))) km" } ?? "—")
                                .monospacedDigit()
                                .gridColumnAlignment(.trailing)
                        }
                        .accessibilityElement(children: .combine)
                    }
                }
            }

            Divider()
            Text("Spela tydligt svenskt tal. Första bedömningen visas tidigast efter 30 sekunder. Längre stapel betyder längre avstånd. Senaste bedömningen ligger kvar under pauser.")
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
    @MainActor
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
            let timing = try worker.start(noiseSuppression: true)
            let listener = Listener()
            let rate: UInt32 = 48000
            let samples = (0 ..< Int(rate) * timing.blockSeconds).map { Float(0.1 * sin(Double($0) * 0.1)) }
            let signal = samples.withUnsafeBytes { Data($0) }
            let silence = Data(count: signal.count)

            func send(_ audio: Data) throws -> ModelReply {
                let reply = try worker.predict(audio, at: rate)
                listener.receive(reply, blockSeconds: timing.blockSeconds, requiredBlocks: timing.requiredBlocks)
                return reply
            }

            guard timing.blockSeconds == 10, timing.requiredBlocks == 3,
                  try send(silence).collectedWindows == 0,
                  try send(signal).assessment == nil,
                  try send(silence).collectedWindows == 1,
                  try send(signal).assessment == nil,
                  let assessment = try send(signal).assessment,
                  (-90...90).contains(assessment.latitude), (-180...180).contains(assessment.longitude),
                  Set(assessment.distancesKm.keys) == Set(ModelWorker.towns),
                  assessment.distancesKm.values.allSatisfy({ $0.isFinite && $0 >= 0 }) else {
                throw AudioTapError("Självtestet fick oväntade svar från Klang-modellen.")
            }
            let timestamp = listener.updated
            guard try send(silence).assessment == nil,
                  listener.assessment == assessment, listener.updated == timestamp,
                  try send(signal).assessment != nil else {
                throw AudioTapError("Självtestet kunde inte behålla resultatet under en paus.")
            }
            print("Självtest klart: tre ljudblock, fyra avstånd och bibehållet resultat vid tystnad.")
        } catch {
            FileHandle.standardError.write(Data("\(error.localizedDescription)\n".utf8))
            exit(1)
        }
    }
}
