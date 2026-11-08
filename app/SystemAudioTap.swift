import CoreAudio
import Foundation

struct AudioTapError: LocalizedError {
    let errorDescription: String?

    init(_ message: String) {
        errorDescription = message
    }
}

final class SystemAudioTap {
    private var tap: AudioObjectID = kAudioObjectUnknown
    private var device: AudioObjectID = kAudioObjectUnknown
    private var ioProc: AudioDeviceIOProcID?
    private var running = false

    func start(blockSeconds: Int, deliver: @escaping (Data, UInt32, DispatchSemaphore) -> Void) throws {
        let description = CATapDescription(monoGlobalTapButExcludeProcesses: [])
        description.isPrivate = true
        description.muteBehavior = .unmuted
        try check(AudioHardwareCreateProcessTap(description, &tap), "skapa ljudavlyssning")

        do {
            var format = AudioStreamBasicDescription()
            var size = UInt32(MemoryLayout.size(ofValue: format))
            var address = AudioObjectPropertyAddress(
                mSelector: kAudioTapPropertyFormat,
                mScope: kAudioObjectPropertyScopeGlobal,
                mElement: kAudioObjectPropertyElementMain
            )
            try check(AudioObjectGetPropertyData(tap, &address, 0, nil, &size, &format),
                      "läsa ljudformat")
            guard format.mFormatID == kAudioFormatLinearPCM,
                  format.mFormatFlags & kAudioFormatFlagIsFloat != 0,
                  format.mFormatFlags & kAudioFormatFlagIsBigEndian == 0,
                  format.mChannelsPerFrame == 1, format.mBytesPerFrame == 4,
                  (8000...192000).contains(format.mSampleRate) else {
                throw AudioTapError("Systemets aktuella ljudformat stöds inte.")
            }

            let settings: [String: Any] = [
                kAudioAggregateDeviceNameKey: "Dialektlyssnaren",
                kAudioAggregateDeviceUIDKey: UUID().uuidString,
                kAudioAggregateDeviceIsPrivateKey: true,
                kAudioAggregateDeviceTapListKey: [
                    [kAudioSubTapUIDKey: description.uuid.uuidString,
                     kAudioSubTapDriftCompensationKey: true]
                ]
            ]
            try check(AudioHardwareCreateAggregateDevice(settings as CFDictionary, &device),
                      "skapa ljudingång")

            let rate = UInt32(format.mSampleRate.rounded())
            let windowBytes = Int(rate) * blockSeconds * MemoryLayout<Float>.size
            let callbackQueue = DispatchQueue(label: "dialects.audio")
            let slot = DispatchSemaphore(value: 1)
            var window = Data(capacity: windowBytes)
            try check(AudioDeviceCreateIOProcIDWithBlock(&ioProc, device, callbackQueue) {
                _, input, _, _, _ in
                guard input.pointee.mNumberBuffers == 1,
                      let bytes = input.pointee.mBuffers.mData else { return }
                var remaining = Int(input.pointee.mBuffers.mDataByteSize)
                var offset = 0
                while remaining > 0 {
                    let count = min(remaining, windowBytes - window.count)
                    window.append(bytes.advanced(by: offset).assumingMemoryBound(to: UInt8.self),
                                  count: count)
                    offset += count
                    remaining -= count
                    if window.count == windowBytes {
                        if slot.wait(timeout: .now()) == .success {
                            deliver(window, rate, slot)
                        }
                        window.removeAll(keepingCapacity: true)
                    }
                }
            }, "koppla in ljudströmmen")
            try check(AudioDeviceStart(device, ioProc), "starta ljudströmmen")
            running = true
        } catch {
            stop()
            throw error
        }
    }

    func stop() {
        if let ioProc {
            if running {
                AudioDeviceStop(device, ioProc)
            }
            AudioDeviceDestroyIOProcID(device, ioProc)
            self.ioProc = nil
        }
        running = false
        if device != kAudioObjectUnknown {
            AudioHardwareDestroyAggregateDevice(device)
            device = kAudioObjectUnknown
        }
        if tap != kAudioObjectUnknown {
            AudioHardwareDestroyProcessTap(tap)
            tap = kAudioObjectUnknown
        }
    }

    deinit {
        stop()
    }

    private func check(_ status: OSStatus, _ action: String) throws {
        guard status == noErr else {
            throw AudioTapError("Kunde inte \(action) (Core Audio \(status)). Kontrollera appens åtkomst till systemljud i Systeminställningar.")
        }
    }
}
