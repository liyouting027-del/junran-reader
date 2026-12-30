import Foundation
import Vision
import ImageIO

// Pixel positions are reported relative to the full raster, origin at top left.
struct Line: Codable {
    let text: String
    let confidence: Float
    let box: [Double]
    let alternatives: [String]
}
do {
    let url = URL(fileURLWithPath: CommandLine.arguments[1])
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["en-US","zh-Hans","zh-Hant"]
    request.usesLanguageCorrection = CommandLine.arguments.contains("--correct")
    request.minimumTextHeight = 0.003
    try VNImageRequestHandler(url: url).perform([request])
    let lines: [Line] = (request.results ?? []).compactMap { result in
        let choices = result.topCandidates(3)
        guard let best = choices.first else { return nil }
        let r = result.boundingBox
        return Line(text:best.string,confidence:best.confidence,
                    box:[r.minX,1-r.maxY,r.maxX,1-r.minY],
                    alternatives:choices.dropFirst().map { $0.string })
    }
    FileHandle.standardOutput.write(try JSONEncoder().encode(lines))
} catch {
    FileHandle.standardError.write(Data(error.localizedDescription.utf8))
    exit(1)
}
