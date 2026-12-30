import CoreGraphics
import ImageIO
import Foundation
let root=URL(fileURLWithPath:CommandLine.arguments[1])
for size in [16,32,128,256,512] {
    for scale in 1...2 {
        let n = size*scale
        let context=CGContext(data:nil,width:n,height:n,bitsPerComponent:8,bytesPerRow:0,space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!
        context.scaleBy(x:CGFloat(n)/100,y:CGFloat(n)/100)
        context.setFillColor(red:0.07,green:0.33,blue:0.28,alpha:1)
        context.addPath(CGPath(roundedRect:CGRect(x:6,y:6,width:88,height:88),cornerWidth:20,cornerHeight:20,transform:nil));context.fillPath()
        context.setFillColor(red:1,green:0.98,blue:0.91,alpha:1)
        for _ in 0...1 {
            context.move(to:CGPoint(x:19,y:73))
            context.addQuadCurve(to:CGPoint(x:48,y:68),control:CGPoint(x:35,y:75))
            context.addLine(to:CGPoint(x:48,y:25))
            context.addQuadCurve(to:CGPoint(x:19,y:30),control:CGPoint(x:35,y:32))
            context.closePath();context.fillPath()
            context.translateBy(x:100,y:0);context.scaleBy(x:-1,y:1)
        }
        context.setFillColor(red:0.72,green:0.26,blue:0.17,alpha:1)
        context.move(to:CGPoint(x:61,y:78));context.addLine(to:CGPoint(x:61,y:49))
        context.addLine(to:CGPoint(x:66,y:53));context.addLine(to:CGPoint(x:71,y:49));context.addLine(to:CGPoint(x:71,y:78))
        context.closePath();context.fillPath()
        let name="icon_\(size)x\(size)"+(scale==2 ? "@2x" : "")+".png"
        let dest=CGImageDestinationCreateWithURL(root.appendingPathComponent(name) as CFURL,"public.png" as CFString,1,nil)!
        CGImageDestinationAddImage(dest,context.makeImage()!,nil)
        if !CGImageDestinationFinalize(dest){exit(1)}
    }
}
