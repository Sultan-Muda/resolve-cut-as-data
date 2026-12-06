// Adds a short, decaying camera jolt to a clip at given frames (for cannon shots, slams, impacts).
//   shake <in.mp4> <out.mp4> <frame:pixels>[,<frame:pixels>...]
// pixels = peak movement at 1920x1080. The jolt decays over about half a second; the picture is
// scaled up only while it shakes, just enough that no edge shows.
import Foundation
import AVFoundation
import CoreImage

let a = CommandLine.arguments
let hits: [(Int, Double)] = a[3].split(separator: ",").map { let p = $0.split(separator: ":"); return (Int(p[0])!, Double(p[1])!) }
let asset = AVURLAsset(url: URL(fileURLWithPath: a[1]))
let track = asset.tracks(withMediaType: .video)[0]
let size = track.naturalSize; let W = Int(size.width), H = Int(size.height)
let fps = track.nominalFrameRate
let reader = try! AVAssetReader(asset: asset)
let out = AVAssetReaderTrackOutput(track: track, outputSettings: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA])
reader.add(out); reader.startReading()
let dst = URL(fileURLWithPath: a[2]); try? FileManager.default.removeItem(at: dst)
let writer = try! AVAssetWriter(outputURL: dst, fileType: .mp4)
let input = AVAssetWriterInput(mediaType: .video, outputSettings: [AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: W, AVVideoHeightKey: H,
  AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: 24_000_000]])
let ad = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes:
  [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA, kCVPixelBufferWidthKey as String: W, kCVPixelBufferHeightKey as String: H])
writer.add(input); writer.startWriting(); writer.startSession(atSourceTime: .zero)
let ci = CIContext(options: [.workingColorSpace: NSNull()])
let k = Double(W) / 1920.0

// smooth pseudo-random wobble in [-1, 1]
func wob(_ f: Double, _ seed: Double) -> Double { (sin(f * 2.9 + seed) * 0.6 + sin(f * 5.3 + seed * 1.7) * 0.4) }

var f = 0
while let sb = out.copyNextSampleBuffer() {
  guard let pb = CMSampleBufferGetImageBuffer(sb) else { continue }
  let t = CMSampleBufferGetPresentationTimeStamp(sb)
  var dx = 0.0, dy = 0.0, rot = 0.0, amp = 0.0
  for (h, px) in hits where f >= h && f < h + 14 {
    let env = exp(-Double(f - h) / 4.0) * px * k
    dx += env * wob(Double(f), Double(h)); dy += env * 0.8 * wob(Double(f), Double(h) + 11); rot += env / (px * k) * 0.0025 * wob(Double(f), Double(h) + 23)
    amp = max(amp, env)
  }
  while !input.isReadyForMoreMediaData { usleep(2000) }
  var opb: CVPixelBuffer?; CVPixelBufferPoolCreatePixelBuffer(nil, ad.pixelBufferPool!, &opb)
  if amp > 0.05 {
    let s = 1 + (amp * 2.2 + 4) / Double(W)
    let cx = Double(W) / 2, cy = Double(H) / 2
    var tr = CGAffineTransform(translationX: -cx, y: -cy)
    tr = tr.concatenating(CGAffineTransform(scaleX: s, y: s)).concatenating(CGAffineTransform(rotationAngle: rot))
    tr = tr.concatenating(CGAffineTransform(translationX: cx + dx, y: cy + dy))
    let img = CIImage(cvPixelBuffer: pb).transformed(by: tr).cropped(to: CGRect(x: 0, y: 0, width: W, height: H))
    ci.render(img, to: opb!)
  } else {
    ci.render(CIImage(cvPixelBuffer: pb), to: opb!)
  }
  ad.append(opb!, withPresentationTime: t)
  f += 1
}
input.markAsFinished(); let sem = DispatchSemaphore(value: 0); writer.finishWriting { sem.signal() }; sem.wait()
print("ok \(f) frames at \(fps) fps")
