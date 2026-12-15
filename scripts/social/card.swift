// Run from the repository root with swift scripts/social/card.swift on macOS.
import AppKit
import CoreText

let root = URL(fileURLWithPath: FileManager.default.currentDirectoryPath)
func image(_ path: String) -> CGImage {
    NSImage(contentsOf: root.appendingPathComponent(path))!.cgImage(forProposedRect:nil,context:nil,hints:nil)!
}
let scale = 2
let bitmap = CGContext(data:nil,width:1200*scale,height:600*scale,bitsPerComponent:8,bytesPerRow:0,
                       space:CGColorSpace(name:CGColorSpace.sRGB)!,bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue)!
bitmap.scaleBy(x:CGFloat(scale),y:CGFloat(scale))
bitmap.interpolationQuality = .high
let bounds = CGRect(x:0,y:0,width:1200,height:600)
bitmap.draw(image("scripts/social/coast.png"),in:bounds)
let ink = NSColor(srgbRed:0.035,green:0.205,blue:0.158,alpha:1)
bitmap.saveGState()
let mark = CGRect(x:549,y:600-134,width:102,height:102)
bitmap.clip(to:mark,mask:image("images/greenskeeper-mark.webp"))
bitmap.setFillColor(ink.cgColor)
bitmap.fill(mark)
bitmap.restoreGState()

// Center by the actual glyph outlines, including the italic overhang.
func line(_ text:String, font:String, size:CGFloat, spacing:CGFloat, top:CGFloat) {
    let label = NSAttributedString(string:text, attributes:[.font:NSFont(name:font,size:size)!, .kern:spacing, .foregroundColor:ink])
    let line = CTLineCreateWithAttributedString(label)
    let box = CTLineGetBoundsWithOptions(line,.useGlyphPathBounds)
    bitmap.textPosition = CGPoint(x:600-box.midX,y:600-top-box.maxY)
    CTLineDraw(line,bitmap)
}
line("Greenskeeper",font:"TimesNewRomanPS-BoldMT",size:94,spacing:-4.4,top:149)
line("Your golf story, beautifully kept.",font:"Georgia-Italic",size:33,spacing:-0.65,top:264)
let final = CGContext(data:nil,width:1200,height:600,bitsPerComponent:8,bytesPerRow:0,
                      space:CGColorSpace(name:CGColorSpace.sRGB)!,bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue)!
final.interpolationQuality = .high
final.draw(bitmap.makeImage()!,in:bounds)
let jpg = NSBitmapImageRep(cgImage:final.makeImage()!).representation(using:.jpeg,properties:[.compressionFactor:0.88])!
try jpg.write(to:root.appendingPathComponent("images/greenskeeper-coast.jpg"))
