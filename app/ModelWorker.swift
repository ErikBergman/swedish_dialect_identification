import Foundation

struct ModelReply: Decodable {
    var ready: Bool?
    var scores: [String: Double]?
    var error: String?
}

final class ModelWorker {
    static let classes = ["Bara", "Burträsk", "Fole", "Orsa"]

    private let process = Process()
    private let input = Pipe()
    private let output = Pipe()

    func start() throws {
        guard let projectPath = Bundle.main.url(forResource: "ProjectPath", withExtension: nil) else {
            throw AudioTapError("Projektvägen saknas. Bygg appen med scripts/listen.sh.")
        }
        let root = URL(fileURLWithPath: try String(contentsOf: projectPath, encoding: .utf8),
                       isDirectory: true)
        process.executableURL = root.appendingPathComponent(".venv/bin/python")
        process.arguments = [root.appendingPathComponent("scripts/live_dialect.py").path]
        process.currentDirectoryURL = root
        process.standardInput = input
        process.standardOutput = output
        try process.run()
        guard try reply().ready == true else {
            throw AudioTapError("Modellen kunde inte startas.")
        }
    }

    func predict(_ audio: Data, at rate: UInt32) throws -> [String: Double]? {
        var header = rate.littleEndian
        try input.fileHandleForWriting.write(contentsOf: Data(bytes: &header, count: 4))
        try input.fileHandleForWriting.write(contentsOf: audio)
        return try reply().scores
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
                let response = try JSONDecoder().decode(ModelReply.self, from: line)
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
