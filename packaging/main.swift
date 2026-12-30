import AppKit
import Foundation
import WebKit
import UniformTypeIdentifiers

final class ReaderApp: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate {
    let child = Process()
    var window: NSWindow!
    var reader: WKWebView!
    let spinner = NSProgressIndicator()
    var downloads = [ObjectIdentifier:(URL,URL)]()
    var titleObserver:NSKeyValueObservation?
    var address: URL?
    var stopping = false
    let pipe = Pipe()
    let errors = Pipe()
    lazy var activeLibrary = library
    var library: URL {
        let parent = Bundle.main.bundleURL.deletingLastPathComponent()
        let dir = parent.appendingPathComponent("资料库", isDirectory: true)
        let fm = FileManager.default
        let existing = parent.appendingPathComponent("俊然阅读器/资料库",isDirectory:true)
        let previous = UserDefaults.standard.string(forKey:"ReaderLibrary")
        if fm.fileExists(atPath:existing.path)
            && fm.fileExists(atPath:parent.appendingPathComponent("俊然阅读器/俊然阅读器.app").path) {return existing}
        if fm.fileExists(atPath:dir.path) {return dir}
        if let previous = previous, fm.fileExists(atPath:previous) {
            return URL(fileURLWithPath:previous,isDirectory:true)
        }
        if parent.path != "/Applications" && parent.lastPathComponent != "Applications" && fm.isWritableFile(atPath: parent.path) {
            return dir
        }
        return fm.urls(for:.applicationSupportDirectory,in:.userDomainMask)[0]
            .appendingPathComponent("俊然阅读器/资料库",isDirectory:true)
    }
    @objc func showReader() {
        window.makeKeyAndOrderFront(nil)
        if let address = address { reader.load(URLRequest(url:address)) }
    }
    @objc func openFolder() { NSWorkspace.shared.open(activeLibrary) }
    @objc func quit() { NSApp.terminate(nil) }
    func applicationShouldHandleReopen(_ sender:NSApplication,hasVisibleWindows:Bool)->Bool {
        window.makeKeyAndOrderFront(nil)
        return true
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool { true }
    func applicationShouldTerminate(_ sender:NSApplication)->NSApplication.TerminateReply {
        if !child.isRunning { return .terminateNow }
        if !stopping {
            stopping = true
            window.title = "俊然阅读器 · 正在退出"
            child.terminate()
        }
        return .terminateLater
    }
    func failed(_ message:String) {
        let alert = NSAlert()
        alert.messageText = "俊然阅读器未能启动"
        alert.informativeText = message.isEmpty ? "请确认整个应用和资料库都位于可写入的本机文件夹中。" : String(message.suffix(700))
        NSApp.activate(ignoringOtherApps:true)
        alert.runModal()
        NSApp.terminate(nil)
    }
    func applicationDidFinishLaunching(_ notification:Notification) {
        let menu = NSMenu()
        func install(_ submenu:NSMenu) {
            let item=NSMenuItem()
            item.submenu=submenu
            menu.addItem(item)
        }
        let item = NSMenuItem()
        let sub = NSMenu()
        sub.addItem(withTitle:"隐藏俊然阅读器",action:#selector(NSApplication.hide(_:)),keyEquivalent:"h")
        sub.addItem(withTitle:"打开资料库", action:#selector(openFolder),keyEquivalent:"l").target = self
        sub.addItem(.separator())
        sub.addItem(withTitle:"退出俊然阅读器", action:#selector(quit),keyEquivalent:"q").target = self
        item.submenu = sub;menu.addItem(item);NSApp.mainMenu = menu
        let fileMenu = NSMenu(title:"文件")
        fileMenu.addItem(withTitle:"导入 PDF…",action:#selector(importPDF),keyEquivalent:"o").target = self
        fileMenu.addItem(withTitle:"我的资料库",action:#selector(shelf),keyEquivalent:"b").target = self
        fileMenu.addItem(withTitle:"导出与存档…",action:#selector(exportBook),keyEquivalent:"e").target = self
        fileMenu.addItem(.separator())
        fileMenu.addItem(withTitle:"关闭窗口",action:#selector(NSWindow.performClose(_:)),keyEquivalent:"w")
        install(fileMenu)
        let editMenu = NSMenu(title:"编辑")
        for (title,selector,key) in [("撤销","undo:","z"),("重做","redo:","Z"),("剪切","cut:","x"),("复制","copy:","c"),("粘贴","paste:","v"),("全选","selectAll:","a")]{
            editMenu.addItem(withTitle:title,action:Selector(selector),keyEquivalent:key)
        }
        install(editMenu)
        let viewMenu = NSMenu(title:"显示")
        viewMenu.addItem(withTitle:"进入全屏",action:#selector(NSWindow.toggleFullScreen(_:)),keyEquivalent:"f").keyEquivalentModifierMask = [.command,.control]
        viewMenu.addItem(withTitle:"最小化",action:#selector(NSWindow.performMiniaturize(_:)),keyEquivalent:"m")
        install(viewMenu)
        window = NSWindow(contentRect:NSRect(x:0,y:0,width:1270,height:834),
                          styleMask:[.titled,.closable,.miniaturizable,.resizable],backing:.buffered,defer:false)
        window.title = "俊然阅读器"
        window.isReleasedWhenClosed = false
        window.minSize = NSSize(width:720,height:520)
        window.collectionBehavior = .fullScreenPrimary
        if let screen = NSScreen.main {
            let bounds = screen.visibleFrame.insetBy(dx:24,dy:18)
            window.setFrame(NSRect(x:0,y:0,width:min(bounds.width,1400),height:min(bounds.height,1000)),display:false)
        }
        window.center()
        _ = window.setFrameAutosaveName("JunranReaderMain")
        let config = WKWebViewConfiguration()
        config.preferences.javaScriptCanOpenWindowsAutomatically = false
        reader = WKWebView(frame:window.contentView!.bounds,configuration:config)
        titleObserver=reader.observe(\.title,options:[.new]) { [weak self] view,_ in
            self?.window.title = view.title ?? "俊然阅读器"
        }
        reader.navigationDelegate = self
        reader.uiDelegate = self
        reader.autoresizingMask = [.width,.height]
        window.contentView = reader
        spinner.style = .spinning
        spinner.translatesAutoresizingMaskIntoConstraints = false
        reader.addSubview(spinner)
        NSLayoutConstraint.activate([spinner.centerXAnchor.constraint(equalTo:reader.centerXAnchor),
                                     spinner.centerYAnchor.constraint(equalTo:reader.centerYAnchor)])
        spinner.startAnimation(nil)
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        let selectedLibrary = activeLibrary
        let root = Bundle.main.resourceURL!
        let code = root.appendingPathComponent("reader",isDirectory:true)
        var env = ProcessInfo.processInfo.environment
        env["JUNRAN_LIBRARY"] = selectedLibrary.path
        env["PORT"] = "18797"
        env["SSL_CERT_FILE"] = root.appendingPathComponent("runtime/lib/python3.12/site-packages/certifi/cacert.pem").path
        child.environment = env
        child.currentDirectoryURL = code
        child.executableURL = root.appendingPathComponent("runtime/bin/python3.12")
        child.arguments = ["-I","-B","-u","-c","import sys;sys.path.insert(0, '.');import app;sys.exit(app.serve())","--desktop"]
        child.standardOutput = pipe;child.standardError = errors
        child.terminationHandler = { [weak self] proc in
            DispatchQueue.main.async {
                guard let self = self else {return}
                if self.stopping { NSApp.reply(toApplicationShouldTerminate:true);return }
                let data = self.errors.fileHandleForReading.readDataToEndOfFile()
                self.failed(String(decoding:data,as:UTF8.self))
            }
        }
        do {try child.run()} catch {failed(error.localizedDescription);return}
        DispatchQueue.global().async {
            while let line = self.nextLine() {
                guard let last = line.split(separator:" ").last,let url = URL(string:String(last)),
                      url.host=="127.0.0.1",url.scheme=="http",url.port != nil else {continue}
                DispatchQueue.main.async {
                    self.address = url
                    UserDefaults.standard.set(selectedLibrary.path,forKey:"ReaderLibrary")
                    self.showReader()
                }
                return
            }
        }
    }
    func command(_ action:String) {
        reader.evaluateJavaScript("document.querySelector('[data-do=\(action)]')?.click()")
    }
    @objc func importPDF() {
        reader.evaluateJavaScript("document.querySelector('#upload').click()")
    }
    @objc func shelf() { command("library") }
    @objc func exportBook() { command("export") }
    func webView(_ webView:WKWebView, didFinish navigation:WKNavigation!) {
        spinner.removeFromSuperview()
        window.makeFirstResponder(reader)

    }
    func webView(_ webView:WKWebView, decidePolicyFor action:WKNavigationAction,
                 decisionHandler:@escaping (WKNavigationActionPolicy)->Void) {
        guard let url=action.request.url,let home=address,url.scheme==home.scheme,
              url.host==home.host,url.port==home.port else {decisionHandler(.cancel);return}
        if url.path=="/file" {decisionHandler(.download);return}
        decisionHandler(url.path=="/" ? .allow : .cancel)
    }
    func webView(_ webView:WKWebView,navigationAction:WKNavigationAction,didBecome download:WKDownload){
        download.delegate=self
    }
    func download(_ download:WKDownload,decideDestinationUsing response:URLResponse,
                  suggestedFilename:String,completionHandler:@escaping(URL?)->Void){
        let panel=NSSavePanel()
        panel.nameFieldStringValue=URLComponents(url:response.url!,resolvingAgainstBaseURL:false)?
            .queryItems?.first(where:{$0.name=="file"})?.value ?? suggestedFilename
        panel.beginSheetModal(for:window){ result in
            guard result == .OK,let dest=panel.url else {completionHandler(nil);return}
            do {
                let dir=try FileManager.default.url(for:.itemReplacementDirectory,in:.userDomainMask,
                                                   appropriateFor:dest,create:true)
                self.downloads[ObjectIdentifier(download)] = (dest,dir)
                completionHandler(dir.appendingPathComponent("export"))
            }catch{self.presentError(error);completionHandler(nil)}
        }
    }
    func downloadDidFinish(_ download:WKDownload){
        guard let (dest,dir)=downloads.removeValue(forKey:ObjectIdentifier(download)) else {return}
        let source=dir.appendingPathComponent("export")
        do{
            if FileManager.default.fileExists(atPath:dest.path){
                _ = try FileManager.default.replaceItemAt(dest,withItemAt:source)
            }else{try FileManager.default.moveItem(at:source,to:dest)}
            try? FileManager.default.removeItem(at:dir)
            NSWorkspace.shared.activateFileViewerSelecting([dest])
        }catch{presentError(error)}
    }
    func download(_ download:WKDownload,didFailWithError error:Error,resumeData:Data?){
        if let (_,dir)=downloads.removeValue(forKey:ObjectIdentifier(download)){
            try? FileManager.default.removeItem(at:dir)
            presentError(error)
        }
    }
    func presentError(_ error:Error) {
        NSAlert(error:error).beginSheetModal(for:window,completionHandler:nil)
    }
    func webView(_ webView:WKWebView,runOpenPanelWith parameters:WKOpenPanelParameters,
                 initiatedByFrame frame:WKFrameInfo,completionHandler:@escaping ([URL]?)->Void){
        let panel=NSOpenPanel()
        panel.allowedContentTypes=[.pdf]
        panel.allowsMultipleSelection=false
        panel.beginSheetModal(for:window){result in completionHandler(result == .OK ? panel.urls : nil)}
    }
    func webView(_ webView:WKWebView,runJavaScriptConfirmPanelWithMessage message:String,
                 initiatedByFrame frame:WKFrameInfo,completionHandler:@escaping(Bool)->Void){
        let alert=NSAlert()
        alert.messageText=message
        alert.addButton(withTitle:"确定")
        alert.addButton(withTitle:"取消")
        alert.beginSheetModal(for:window){answer in completionHandler(answer == .alertFirstButtonReturn)}
    }
    func webView(_ view:WKWebView,didFailProvisionalNavigation navigation:WKNavigation!,withError error:Error){
        if !stopping {presentError(error)}
    }
    func webViewWebContentProcessDidTerminate(_ webView:WKWebView) {
        if !stopping {showReader()}
    }
    func nextLine()->String? {
        var data=Data()
        while true {
            let byte=pipe.fileHandleForReading.readData(ofLength:1)
            if byte.isEmpty {return nil}
            if byte.first==10 {return String(decoding:data,as:UTF8.self)}
            data.append(byte)
        }
    }
}
let delegate=ReaderApp()
let app=NSApplication.shared
app.setActivationPolicy(.regular)
app.delegate=delegate
app.run()
