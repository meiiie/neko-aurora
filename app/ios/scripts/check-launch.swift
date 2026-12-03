// Check the actual rendered simulator screen before distributing a portable IPA.
import Foundation
import Vision

guard CommandLine.arguments.count == 2 else { exit(2) }
let screenshot = URL(fileURLWithPath: CommandLine.arguments[1])
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
try VNImageRequestHandler(url: screenshot).perform([request])
let lines = (request.results ?? []).compactMap { result in
    result.topCandidates(1).first?.string.folding(options: [.diacriticInsensitive, .caseInsensitive],
                                                 locale: Locale(identifier: "en_US_POSIX")).lowercased()
}
let title = lines.contains { $0.contains("neko aurora") }
let workspaceControl = lines.contains { $0.contains("mo aurora") || $0.contains("ten-mien-cua-ban") }
guard title && workspaceControl else { exit(1) }
print("Verified the Aurora title and workspace form on the iPhone simulator.")
