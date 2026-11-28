import Foundation

struct ModelAssessment: Decodable, Equatable {
    let latitude: Double
    let longitude: Double
    let distancesKm: [String: Double]
}

struct ModelReply: Decodable {
    let ready: Bool?
    let windowSeconds: Int?
    let requiredWindows: Int?
    let collectedWindows: Int?
    let lowSignal: Bool?
    let assessment: ModelAssessment?
    let error: String?
}

final class ModelWorker {
    static let towns = ["Bara", "Burträsk", "Fole", "Orsa"]

    private let process = Process()
    private let input = Pipe()
    private let output = Pipe()

    func start(noiseSuppression: Bool) throws -> (blockSeconds: Int, requiredBlocks: Int) {
        guard let projectPath = Bundle.main.url(forResource: "ProjectPath", withExtension: nil) else {
            throw AudioTapError("Projektvägen saknas. Bygg appen med scripts/listen.sh.")
        }
        let root = URL(fileURLWithPath: try String(contentsOf: projectPath, encoding: .utf8),
                       isDirectory: true)
        process.executableURL = root.appendingPathComponent(".venv/bin/python")
        let scriptPath = root.appendingPathComponent("scripts/live_dialect.py").path
        process.arguments = noiseSuppression ? [scriptPath, "--noise-suppression"] : [scriptPath]
        process.currentDirectoryURL = root
        process.standardInput = input
        process.standardOutput = output
        try process.run()
        let response = try reply()
        guard response.ready == true, let seconds = response.windowSeconds, (1...30).contains(seconds),
              let required = response.requiredWindows, (1...10).contains(required) else {
            throw AudioTapError("Modellen kunde inte startas.")
        }
        return (seconds, required)
    }

    func predict(_ audio: Data, at rate: UInt32) throws -> ModelReply {
        var header = rate.littleEndian
        try input.fileHandleForWriting.write(contentsOf: Data(bytes: &header, count: 4))
        try input.fileHandleForWriting.write(contentsOf: audio)
        return try reply()
    }

    func close() {
        try? input.fileHandleForWriting.close()
        try? output.fileHandleForReading.close()
    }

    private func reply() throws -> ModelReply {
        var line = Data()
        while line.count < 4096,
              let byte = try output.fileHandleForReading.read(upToCount: 1), !byte.isEmpty {
            if byte.first == 10 {
                let decoder = JSONDecoder()
                decoder.keyDecodingStrategy = .convertFromSnakeCase
                let response = try decoder.decode(ModelReply.self, from: line)
                if let error = response.error {
                    throw AudioTapError(error)
                }
                return response
            }
            line.append(byte)
        }
        throw AudioTapError("Modellprocessen gav inget läsbart svar.")
    }
}
