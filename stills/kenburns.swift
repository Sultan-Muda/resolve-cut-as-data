// Renders a still as a 1920x1080, 24 fps H.264 clip with a smooth camera move.
// Usage: swift kenburns.swift <image> <out.mp4> <seconds> <cx0> <cy0> <z0> <cx1> <cy1> <z1>
// cx, cy: centre of the frame as a fraction of the image; z: zoom (1 = whole image width).
import Foundation
import AVFoundation
import CoreGraphics
import ImageIO

let a = CommandLine.arguments
let src = URL(fileURLWithPath: a[1]), out = URL(fileURLWithPath: a[2])
let secs = Double(a[3])!
let p0 = (Double(a[4])!, Double(a[5])!, Double(a[6])!)
let p1 = (Double(a[7])!, Double(a[8])!, Double(a[9])!)
let W = 1920, H = 1080, fps: Int32 = 24
let n = Int((secs * Double(fps)).rounded())

guard let isrc = CGImageSourceCreateWithURL(src as CFURL, nil),
      let img = CGImageSourceCreateImageAtIndex(isrc, 0, nil) else { fatalError("cannot read image") }
let iw = Double(img.width), ih = Double(img.height)

try? FileManager.default.removeItem(at: out)
let writer = try! AVAssetWriter(outputURL: out, fileType: .mp4)
let settings: [String: Any] = [AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: W, AVVideoHeightKey: H,
  AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: 20_000_000]]
let input = AVAssetWriterInput(mediaType: .video, outputSettings: settings)
input.expectsMediaDataInRealTime = false
let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes:
  [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32ARGB, kCVPixelBufferWidthKey as String: W, kCVPixelBufferHeightKey as String: H])
writer.add(input); writer.startWriting(); writer.startSession(atSourceTime: .zero)

func ease(_ t: Double) -> Double { return t < 0.5 ? 4*t*t*t : 1 - pow(-2*t + 2, 3)/2 }

for f in 0..<n {
  while !input.isReadyForMoreMediaData { usleep(2000) }
  let t = n > 1 ? ease(Double(f) / Double(n - 1)) : 0
  let cx = p0.0 + (p1.0 - p0.0)*t, cy = p0.1 + (p1.1 - p0.1)*t, z = p0.2 + (p1.2 - p0.2)*t
  // crop rectangle in image pixels, 16:9, kept inside the image
  var cw = iw / z, ch = cw * 9.0 / 16.0
  if ch > ih { ch = ih; cw = ch * 16.0 / 9.0 }
  var x = cx*iw - cw/2, y = cy*ih - ch/2
  x = max(0, min(iw - cw, x)); y = max(0, min(ih - ch, y))
  var pb: CVPixelBuffer?
  CVPixelBufferPoolCreatePixelBuffer(nil, adaptor.pixelBufferPool!, &pb)
  CVPixelBufferLockBaseAddress(pb!, [])
  let ctx = CGContext(data: CVPixelBufferGetBaseAddress(pb!), width: W, height: H, bitsPerComponent: 8,
    bytesPerRow: CVPixelBufferGetBytesPerRow(pb!), space: CGColorSpaceCreateDeviceRGB(),
    bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue)!
  ctx.interpolationQuality = .high
  let s = Double(W) / cw
  // CoreGraphics origin is bottom-left; image y runs top-down in our fractions
  let drawRect = CGRect(x: -x*s, y: -(ih - y - ch)*s, width: iw*s, height: ih*s)
  ctx.draw(img, in: drawRect)
  CVPixelBufferUnlockBaseAddress(pb!, [])
  adaptor.append(pb!, withPresentationTime: CMTime(value: CMTimeValue(f), timescale: fps))
}
input.markAsFinished()
let sem = DispatchSemaphore(value: 0)
writer.finishWriting { sem.signal() }
sem.wait()
print("ok \(n) frames -> \(out.lastPathComponent)")
