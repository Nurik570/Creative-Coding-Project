import AppKit
import QuartzCore
import AVFoundation
import CoreGraphics
import CoreMedia
import Foundation

private let ink = NSColor(calibratedWhite: 0.015, alpha: 1)
private let ivory = NSColor(calibratedRed: 0.96, green: 0.91, blue: 0.84, alpha: 1)
private let muted = NSColor(calibratedRed: 0.68, green: 0.65, blue: 0.61, alpha: 1)
private let accent = NSColor(calibratedRed: 0.52, green: 0.10, blue: 0.13, alpha: 1)
private let fm = FileManager.default
private let root = fm.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/MOGG AI", isDirectory: true)
private let resources = Bundle.main.resourceURL!
@MainActor private func text(_ s: String, _ size: CGFloat = 14, _ weight: NSFont.Weight = .regular, _ color: NSColor = .white) -> NSTextField {
    let t = NSTextField(wrappingLabelWithString: s)
    t.font = .systemFont(ofSize: size, weight: weight); t.textColor = color; t.maximumNumberOfLines = 0
    t.setContentHuggingPriority(.defaultHigh, for: .vertical)
    return t
}
@MainActor private func image(_ name: String) -> NSImageView {
    let v = NSImageView(); v.image = NSImage(contentsOf: resources.appendingPathComponent(name)); v.imageScaling = .scaleProportionallyUpOrDown; return v
}
@MainActor private func editorial(_ size: CGFloat) -> NSFont {
    NSFont(name: "Baskerville", size: size) ?? NSFont.systemFont(ofSize: size, weight: .light)
}
@MainActor final class LayoutView: NSView {
    var arrange: ((NSRect) -> Void)?
    override func layout() { super.layout(); arrange?(bounds) }
    override func setFrameSize(_ newSize: NSSize) { super.setFrameSize(newSize); needsLayout=true }
}
fileprivate struct Pose {
    let en: String; let illustration: String
}
private let basePoses = [Pose(en:"Look into the lens.",illustration:"lens"),
    Pose(en:"Slowly turn your head.",illustration:"turn"),
    Pose(en:"Adjust your collar.",illustration:"collar"),
    Pose(en:"Brush your hair back.",illustration:"hair"),
    Pose(en:"Turn one shoulder.",illustration:"shoulder"),
    Pose(en:"Hold your final pose.",illustration:"hold")]
@MainActor final class FilmProgress: NSView {
    var doubleValue: Double=0 { didSet { needsDisplay=true } }
    override func draw(_ dirtyRect:NSRect) {
        let line=NSRect(x:0,y:(bounds.height-2)/2,width:bounds.width,height:2)
        NSColor(calibratedWhite:0.20,alpha:1).setFill();NSBezierPath(rect:line).fill()
        ivory.setFill();NSBezierPath(rect:NSRect(x:0,y:line.minY,width:line.width*CGFloat(max(0,min(100,doubleValue))/100),height:2)).fill()
    }
}
@MainActor final class MediaSurface: NSView {
    private var media: CALayer?
    override init(frame: NSRect) { super.init(frame: frame); wantsLayer = true; layer?.backgroundColor = NSColor.black.cgColor; layer?.masksToBounds = true }
    required init?(coder: NSCoder) { fatalError() }
    func show(_ mediaLayer: CALayer?) { media?.removeFromSuperlayer(); media = mediaLayer; if let m = mediaLayer { layer?.addSublayer(m); m.frame = bounds }; needsLayout = true }
    private func resizeMedia() { CATransaction.begin(); CATransaction.setDisableActions(true); media?.frame = bounds; CATransaction.commit() }
    override func layout() { super.layout(); resizeMedia() }
    override func setFrameSize(_ newSize: NSSize) { super.setFrameSize(newSize); resizeMedia() }
    var videoReady: Bool { (media as? AVPlayerLayer)?.isReadyForDisplay ?? false }
}
final class NativeCamera: NSObject, AVCaptureFileOutputRecordingDelegate {
    let session = AVCaptureSession()
    private let queue = DispatchQueue(label: "mogg.camera")
    private let movie = AVCaptureMovieFileOutput()
    private var completion: ((Result<URL, Error>) -> Void)?
    var onStarted: (() -> Void)?
    static func devices() -> [AVCaptureDevice] { AVCaptureDevice.devices(for: .video) }
    static func error(_ msg: String) -> NSError { NSError(domain: "MOGG Camera", code: 1, userInfo: [NSLocalizedDescriptionKey: msg]) }
    func prepare(deviceID: String?, done: @escaping (Result<Void, Error>) -> Void) {
        func open() {
            self.queue.async {
                do {
                    let devices = Self.devices()
                    guard let device = devices.first(where: { $0.uniqueID == deviceID }) ?? devices.first(where: {$0.deviceType == .builtInWideAngleCamera}) ?? devices.first else { throw Self.error("No camera detected. Open the MacBook lid or connect a camera.") }
                    let input = try AVCaptureDeviceInput(device: device)
                    self.session.beginConfiguration()
                    for old in self.session.inputs { self.session.removeInput(old) }
                    for old in self.session.outputs { self.session.removeOutput(old) }
                    if self.session.canSetSessionPreset(.hd1920x1080) { self.session.sessionPreset = .hd1920x1080 }
                    else if self.session.canSetSessionPreset(.high) { self.session.sessionPreset = .high }
                    guard self.session.canAddInput(input), self.session.canAddOutput(self.movie) else { self.session.commitConfiguration(); throw Self.error("Could not configure this camera.") }
                    self.session.addInput(input); self.session.addOutput(self.movie); self.movie.maxRecordedDuration = CMTime(seconds: 25, preferredTimescale: 600)
                    if let c = self.movie.connection(with: .video), c.isVideoMirroringSupported { c.automaticallyAdjustsVideoMirroring = false; c.isVideoMirrored = false }
                    self.session.commitConfiguration(); self.session.startRunning()
                    if let c=self.movie.connection(with:.video),c.isVideoMirroringSupported { c.automaticallyAdjustsVideoMirroring=false;c.isVideoMirrored=false }
                    guard self.session.isRunning else { throw Self.error("Camera failed to start. Close other camera apps and retry.") }
                    DispatchQueue.main.async { done(.success(())) }
                } catch { DispatchQueue.main.async { done(.failure(error)) } }
            }
        }
        switch AVCaptureDevice.authorizationStatus(for: .video) {
        case .authorized: open()
        case .notDetermined: AVCaptureDevice.requestAccess(for: .video) { granted in if granted { open() } else { DispatchQueue.main.async { done(.failure(Self.error("Allow MOGG AI under System Settings → Privacy & Security → Camera, then retry."))) } } }
        default: done(.failure(Self.error("Camera access denied. Enable MOGG AI in System Settings → Privacy & Security → Camera. If your Mac is closed, open its lid.")))
        }
    }
    func record(to url: URL, completion: @escaping (Result<URL, Error>) -> Void) { queue.async { self.completion = completion; self.movie.startRecording(to: url, recordingDelegate: self) } }
    func stop() { queue.async { if self.movie.isRecording { self.movie.stopRecording() } else if self.session.isRunning { self.session.stopRunning() } } }
    func shutdown() { queue.async { if self.session.isRunning && !self.movie.isRecording { self.session.stopRunning() } } }
    func fileOutput(_ output: AVCaptureFileOutput, didStartRecordingTo fileURL: URL, from connections: [AVCaptureConnection]) { DispatchQueue.main.async { self.onStarted?() } }
    func fileOutput(_ output: AVCaptureFileOutput, didFinishRecordingTo outputFileURL: URL, from connections: [AVCaptureConnection], error: Error?) {
        let result: Result<URL, Error>
        if let error = error, ((error as NSError).userInfo[AVErrorRecordingSuccessfullyFinishedKey] as? Bool) != true { result = .failure(error) } else { result = .success(outputFileURL) }
        queue.async { if self.session.isRunning { self.session.stopRunning() }; let callback = self.completion; self.completion = nil; DispatchQueue.main.async { callback?(result) } }
    }
}
@MainActor final class RevealPhoto: NSView {
    private static let anchors: [String:[CGFloat]] = {
        guard let data = try? Data(contentsOf: resources.appendingPathComponent("portraits/framing.json")),
              let values = try? JSONDecoder().decode([String:[CGFloat]].self, from:data) else { return [:] }
        return values
    }()
    private var anchor = CGPoint(x:0.5,y:0.38)
    private var portrait: NSImage?
    func show(_ name: String?) {
        let point = name.flatMap { Self.anchors[$0] } ?? [0.5,0.38]
        anchor = CGPoint(x:point[0],y:point[1])
        portrait = name.flatMap { NSImage(contentsOf: resources.appendingPathComponent("portraits/\($0).jpg")) }
        isHidden = portrait == nil
        needsDisplay = true
    }
    override func draw(_ dirtyRect: NSRect) {
        guard let photo = portrait, photo.size.width > 0, photo.size.height > 0 else { return }
        NSColor.black.setFill()
        bounds.fill()
        let scale = max(bounds.width/photo.size.width, bounds.height/photo.size.height)
        let width = photo.size.width*scale, height = photo.size.height*scale
        let x = min(0,max(bounds.width-width,bounds.midX-width*anchor.x))
        let y = min(0,max(bounds.height-height,bounds.height*0.60-height*(1-anchor.y)))
        NSGraphicsContext.current?.imageInterpolation = .high
        photo.draw(in:NSRect(x:x,y:y,width:width,height:height))
        NSGradient(starting:NSColor.black.withAlphaComponent(0.86),ending:.clear)?
            .draw(in:NSRect(x:0,y:0,width:bounds.width,height:bounds.height*0.52),angle:90)

    }
    override func hitTest(_ point: NSPoint) -> NSView? { nil }
}
@MainActor final class Audience: NSObject {
    var window: NSWindow?
    let surface = MediaSurface(frame: .zero)
    let photo = RevealPhoto()
    private let body = LayoutView()
    private let mark = image("marquee.png")
    private let heading = text("Everyone deserves an edit.", 54, .regular, ivory)
    private let detail = text("", 24, .regular, muted)
    private let poseArt = image("poses/lens.png")
    private let counter = text("", 24, .medium, ivory)
    override init() {
        super.init(); body.wantsLayer = true; body.layer?.backgroundColor = ink.cgColor
        photo.isHidden=true
        for v in [photo, surface, mark, heading, detail, poseArt, counter] as [NSView] { body.addSubview(v) }
        heading.alignment = .center; detail.alignment = .center; counter.alignment = .center
        poseArt.isHidden = true; counter.isHidden = true; surface.isHidden = true
        body.arrange = { [weak self] r in
            guard let self = self else { return }; let w=r.width,h=r.height
            self.photo.frame=r
            self.surface.frame=r
            let pose = !self.poseArt.isHidden
            self.mark.frame = NSRect(x:w*0.04, y:h*0.19, width:w*0.92, height:h*0.78)
            self.poseArt.frame=NSRect(x:(w-h*0.30)/2,y:h*0.48,width:h*0.30,height:h*0.30)
            self.heading.font=pose ? .systemFont(ofSize:min(62,max(32,h*0.060)),weight:.medium) : editorial(min(72,max(36,h*0.068)))
            self.heading.frame=NSRect(x:w*0.08,y:h*0.27,width:w*0.84,height:h*0.16)
            self.detail.font = .systemFont(ofSize:min(34,max(19,h*0.032)))
            self.detail.frame=NSRect(x:w*0.08,y:h*0.13,width:w*0.84,height:h*0.12)
            self.counter.frame=NSRect(x:w*0.25,y:h*0.055,width:w*0.5,height:h*0.05)
            if !pose {
                self.heading.font = editorial(min(50, h*0.047))
                self.heading.frame = NSRect(x:w*0.06, y:h*0.09, width:w*0.88, height:h*0.07)
                self.detail.frame = NSRect(x:w*0.06, y:h*0.025, width:w*0.88, height:h*0.06)
            }
        }
    }
    func show(on screen: NSScreen) {
        if window == nil { let w=NSWindow(contentRect:screen.frame,styleMask:.borderless,backing:.buffered,defer:false); w.isReleasedWhenClosed=false; w.backgroundColor=ink; w.level = .normal; w.collectionBehavior=[.canJoinAllSpaces,.fullScreenAuxiliary]; w.contentView=body; window=w }
        window?.setFrame(screen.frame,display:true); window?.orderFrontRegardless()
    }
    func reveal(_ name:String, _ detailText:String) {
        status(name,detailText)
        mark.isHidden=true
        photo.show(name)
    }
    func close() { surface.show(nil); window?.orderOut(nil) }
    func status(_ title: String, _ message: String) { photo.show(nil); surface.show(nil); surface.isHidden=true; mark.isHidden=false; heading.isHidden=false; detail.isHidden=false; poseArt.isHidden=true; counter.isHidden=true; heading.stringValue=title; detail.stringValue=message; body.needsLayout=true }
    fileprivate func guide(_ pose: Pose, step: Int) { photo.show(nil); surface.show(nil); surface.isHidden=true; mark.isHidden=true; heading.isHidden=false; detail.isHidden=false; poseArt.isHidden=false; counter.isHidden=false; heading.stringValue=pose.en; detail.stringValue=""; poseArt.image=NSImage(contentsOf:resources.appendingPathComponent("poses/\(pose.illustration).png")); counter.stringValue="\(step) / 6"; body.needsLayout=true }
    func play(_ player: AVPlayer) { photo.show(nil); for v in [mark,heading,detail,poseArt,counter] as [NSView] { v.isHidden=true }; surface.isHidden=false; let l=AVPlayerLayer(player:player); l.videoGravity = .resizeAspect; surface.show(l); body.needsLayout=true }
}
@MainActor final class Operator: NSObject, NSApplicationDelegate, NSWindowDelegate {
    private var window: NSWindow!
    private let camera = NativeCamera(), audience = Audience(), media = MediaSurface(frame:.zero)
    private let stage = text("Everyone deserves an edit.", 44, .regular, ivory), sub = text("", 20, .regular, muted)
    private let progress = FilmProgress(), timerLabel = text("", 14, .medium, muted)
    private let health = text("Checking engine…", 12, .medium, muted), details = text("", 13, .regular, muted)
    private let cameraList = NSPopUpButton(frame:.zero,pullsDown:false), displayList = NSPopUpButton(frame:.zero,pullsDown:false), flashes = NSButton(checkboxWithTitle:"Enable extra light flashes (operator only)", target:nil, action:nil)
    private var startButton: NSButton!, replayButton: NSButton!, settingsButton: NSButton!
    private let canvas=LayoutView(), mark=image("marquee.png"), poseArt=image("poses/lens.png")
    private let eyebrow=text("THE CULT OF APPEARANCE", 11, .medium, muted)
    private var lastPrompt = -1
    private var props = false
    private var audiencePlayer: AVPlayer?, playbackCheck: Timer?, startPlaybackTimer: Timer?
    private var playbackGeneration=UUID()
    private var lastDiagnostic=""
    private var diagnosticRunning=false
    private var devices: [AVCaptureDevice] = [], screens: [NSScreen] = []
    private var timer: Timer?, polling: Timer?, process: Process?, player: AVPlayer?, playObserver: NSObjectProtocol?, endObserver: NSObjectProtocol?, logHandle: FileHandle?, logTail = "", logLines: [String] = []
    private var sessionFiles = Set<URL>()
    private var phase = "ready", startedAt = Date(), captureURL: URL?, lastInput: URL?, lastOwnedInput = false, currentOutput: URL?, lastLog: URL?, cancelled = false, isCameraOpening = false, isStartingRecording = false
    private var celebrityPool = 0
    private let revealPhoto = RevealPhoto()
    private var revealNames: [String] = []
    private var engineReady = false, projected = false, manuallyMacOnly = false, matchTitle = "", matchDetail = ""
    private var prompts: [Pose] {
        var p=basePoses
        if props { p[3]=Pose(en:"Put on the sunglasses.",illustration:"glasses"); p[4]=Pose(en:"Adjust the cap.",illustration:"cap") }
        return p
    }
    private var outputs: URL { root.appendingPathComponent("outputs",isDirectory:true) }
    private var library: URL { root.appendingPathComponent("music",isDirectory:true) }
    private var captures: URL { root.appendingPathComponent("captures",isDirectory:true) }
    private var python: URL { root.appendingPathComponent(".venv/bin/python") }
    private func button(_ title: String, _ action: Selector, prominent: Bool = false) -> NSButton {
        let b=NSButton(title:title,target:self,action:action); b.bezelStyle = .rounded; b.controlSize = .large; b.font = .systemFont(ofSize:15,weight:prominent ? .semibold : .regular)
        if prominent { b.bezelColor=accent }; return b
    }
    func applicationDidFinishLaunching(_ notification: Notification) {
        for folder in [root,outputs,library,captures,root.appendingPathComponent("cache")] { try? fm.createDirectory(at:folder,withIntermediateDirectories:true) }
        props=UserDefaults.standard.bool(forKey:"props")
        window=NSWindow(contentRect:NSRect(x:0,y:0,width:1080,height:720),styleMask:[.titled,.closable,.miniaturizable,.resizable],backing:.buffered,defer:false)
        window.title="MOGG AI Premiere";window.minSize=NSSize(width:800,height:610);window.delegate=self;window.appearance=NSAppearance(named:.darkAqua);window.isReleasedWhenClosed=false
        canvas.wantsLayer=true;canvas.layer?.backgroundColor=ink.cgColor;window.contentView=canvas
        startButton=button("Begin",#selector(primaryAction),prominent:true)
        replayButton=button("Replay",#selector(replay))
        settingsButton=button("⋯",#selector(showSettings));settingsButton.toolTip="Operator settings";settingsButton.setAccessibilityLabel("Operator settings")
        media.layer?.borderWidth=1;media.layer?.borderColor=NSColor(calibratedWhite:0.25,alpha:1).cgColor
        eyebrow.alignment = .center; stage.alignment = .center;sub.alignment = .center;timerLabel.alignment = .center;details.alignment = .center
        cameraList.target=self;cameraList.action=#selector(cameraChoice);displayList.target=self;displayList.action=#selector(displayChoice);flashes.state = .off
        revealPhoto.isHidden=true
        for v in [revealPhoto,mark,media,eyebrow,stage,sub,poseArt,progress,timerLabel,details,startButton,replayButton,settingsButton] as [NSView] { canvas.addSubview(v) }
        canvas.arrange={ [weak self] r in self?.arrange(r) }
        window.center();window.makeKeyAndOrderFront(nil);NSApp.activate(ignoringOtherApps:true)
        NotificationCenter.default.addObserver(self,selector:#selector(screenChanged),name:NSApplication.didChangeScreenParametersNotification,object:nil)
        refreshCameras();refreshScreens();resetText();setPhase("ready");diagnostics()
    }
    private func arrange(_ r:NSRect) {
        let w=r.width,h=r.height
        settingsButton.frame=NSRect(x:w-67,y:h-57,width:40,height:30)
        revealPhoto.frame = r
        if phase != "match" { revealPhoto.isHidden=true }
        let welcome = phase == "ready"
        let filming = ["countdown","recording","finishing","playing"].contains(phase)
        mark.isHidden = !welcome
        media.isHidden = !filming
        poseArt.isHidden = phase != "recording"
        progress.isHidden = !["recording","rendering"].contains(phase)
        sub.isHidden = filming || welcome
        eyebrow.isHidden = welcome
        if welcome {
            mark.frame = NSRect(x:w*0.04,y:140,width:w*0.92,height:h-156)
            stage.font = editorial(25)
            stage.frame = NSRect(x:20,y:97,width:w-40,height:35)
            startButton.frame = NSRect(x:w/2-82,y:48,width:164,height:40)
            timerLabel.frame = NSRect(x:30,y:16,width:w-60,height:24)
        } else if filming {
            let height = min(h-16,(w-304)*16/9)
            let width = height*9/16
            media.frame = NSRect(x:(w-width)/2,y:(h-height)/2,width:width,height:height)
            let gutter = media.frame.minX
            let rail = gutter-24
            let right = media.frame.maxX+12
            eyebrow.frame = NSRect(x:12,y:h*0.62,width:rail,height:22)
            stage.font = editorial(min(35,max(23,rail*0.12)))
            stage.frame = NSRect(x:12,y:h*0.38,width:rail,height:h*0.23)
            let art = min(92,rail*0.55)
            poseArt.frame = NSRect(x:(gutter-art)/2,y:h*0.36-art,width:art,height:art)
            timerLabel.frame = NSRect(x:right,y:h*0.48,width:rail,height:64)
            progress.frame = NSRect(x:right+12,y:h*0.47,width:rail-24,height:4)
            startButton.frame = NSRect(x:right,y:55,width:rail,height:42)
            replayButton.frame = NSRect(x:right,y:17,width:rail,height:32)
        } else if phase == "match" {
            eyebrow.frame = NSRect(x:24,y:145,width:w-48,height:22)
            stage.font = editorial(min(60, w*0.057))
            stage.frame = NSRect(x:24,y:75,width:w-48,height:66)
            sub.isHidden = true
            let mid = w/2
            replayButton.frame = NSRect(x:mid-166,y:22,width:104,height:38)
            startButton.frame = NSRect(x:mid-50,y:22,width:216,height:38)
        } else {
            eyebrow.frame = NSRect(x:20,y:h*0.64,width:w-40,height:24)
            stage.font = editorial(min(64,w*0.06))
            stage.frame = NSRect(x:24,y:h*0.48,width:w-48,height:h*0.14)
            sub.frame = NSRect(x:32,y:h*0.39,width:w-64,height:h*0.08)
            details.frame = NSRect(x:w*0.12,y:h*0.20,width:w*0.76,height:h*0.17)
            progress.frame = NSRect(x:w*0.35,y:h*0.35,width:w*0.30,height:6)
            timerLabel.frame = NSRect(x:24,y:82,width:w-48,height:40)
            startButton.frame = NSRect(x:w/2-110,y:28,width:220,height:42)
            replayButton.frame = NSRect(x:w/2-72,y:83,width:144,height:34)
        }
    }
    @objc private func primaryAction() {
        switch phase {
        case "ready": start()
        case "countdown","recording": cancelCapture()
        case "playing","match": next()
        case "error": if lastInput != nil && engineReady { retry() } else { next() }
        default: break
        }
    }
    @objc func showSettings() {
        let menu=NSMenu(title:"Operator settings");menu.autoenablesItems=false
        func add(_ title:String,_ action:Selector,_ enabled:Bool=true,_ checked:Bool=false) {
            let i=NSMenuItem(title:title,action:action,keyEquivalent:"");i.target=self;i.isEnabled=enabled;i.state=checked ? .on : .off;menu.addItem(i)
        }
        func choices(_ title:String,_ popup:NSPopUpButton,_ action:Selector,_ enabled:Bool) {
            let group=NSMenuItem(title:title,action:nil,keyEquivalent:"");let sub=NSMenu(title:title);sub.autoenablesItems=false
            for (index, item) in popup.itemArray.enumerated() { let i=NSMenuItem(title:item.title,action:action,keyEquivalent:"");i.target=self;i.tag=index;i.state=index==popup.indexOfSelectedItem ? .on : .off;i.isEnabled=enabled;sub.addItem(i) }
            group.submenu=sub;menu.addItem(group)
        }
        refreshCameras();choices("Camera",cameraList,#selector(selectCamera(_:)),!busy);choices("Audience screen",displayList,#selector(selectDisplay(_:)),true)
        add("Props ready (sunglasses & cap)",#selector(toggleProps),!busy,props)
        add("Extra light flashes",#selector(toggleFlashes),!busy,flashes.state == .on)
        menu.addItem(.separator())
        add("Import video…",#selector(importVideo),!busy && engineReady)
        add("Retry last footage",#selector(retry),!busy && engineReady && lastInput != nil)
        add("Open finished edit in player…",#selector(openCurrentEdit),!busy && currentOutput != nil)
        add("Music library…",#selector(openMusicFolder),!busy);add("Saved edits…",#selector(openOutputs))
        menu.addItem(.separator());add("System status…",#selector(showSystemCheck),!busy);add("Refresh music & engine",#selector(diagnostics),!busy && !diagnosticRunning);add("Camera permissions…",#selector(cameraSettings));add("Delete current session…",#selector(deleteSession),!busy && (lastOwnedInput || currentOutput != nil))
        menu.popUp(positioning:nil,at:NSPoint(x:0,y:settingsButton.bounds.minY-4),in:settingsButton)
    }
    @objc private func selectCamera(_ sender:NSMenuItem) { cameraList.selectItem(at:sender.tag);cameraChoice() }
    @objc private func selectDisplay(_ sender:NSMenuItem) { manuallyMacOnly=sender.tag==0;displayList.selectItem(at:sender.tag);displayChoice() }
    @objc private func toggleProps() { props.toggle();UserDefaults.standard.set(props,forKey:"props");if phase=="ready" { resetText() } }
    @objc private func toggleFlashes() { flashes.state=flashes.state == .on ? .off : .on }
    @objc private func openCurrentEdit() { guard let u=currentOutput,fm.fileExists(atPath:u.path) else{return};startPlaybackTimer?.invalidate();startPlaybackTimer=nil;playbackCheck?.invalidate();playbackCheck=nil;player?.pause();audiencePlayer?.pause();NSWorkspace.shared.open(u) }
    @objc private func showSystemCheck() { updateHealth();alert("System status",health.stringValue+"\n\n"+lastDiagnostic+"\n\nConnect the display in extended mode. Keep the MacBook lid open.") }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply { if busy { alert("Session in progress","Finish the current capture or render before quitting."); return .terminateCancel }; stopPlayback(); audience.close(); return .terminateNow }
    func windowShouldClose(_ sender: NSWindow) -> Bool { if busy { alert("Session in progress","Finish the current capture or render before closing."); return false }; audience.close(); return true }
    func windowWillClose(_ notification: Notification) { NSApp.terminate(nil) }
    private var busy: Bool { ["opening","countdown","recording","finishing","rendering"].contains(phase) }
    private func setPhase(_ p: String) { phase=p; updateControls() }
    private func updateControls() {
        guard startButton != nil else { return }
        startButton.isHidden=false;startButton.isEnabled=true;startButton.keyEquivalent=""
        switch phase {
        case "ready": startButton.title="Begin";startButton.isEnabled=engineReady;startButton.keyEquivalent="\r"
        case "countdown","recording": startButton.title="Cancel"
        case "playing","match": startButton.title="Next participant";startButton.keyEquivalent="\r"
        case "error": startButton.title=(lastInput != nil && engineReady) ? "Try again" : "Return"
        default: startButton.isHidden=true;startButton.isEnabled=false
        }
        replayButton.isHidden = !["playing","match"].contains(phase);replayButton.isEnabled=currentOutput.map{fm.fileExists(atPath:$0.path)} == true
        details.isHidden=phase != "error"
        timerLabel.isHidden = phase == "ready" && engineReady
        canvas.needsLayout=true;canvas.layoutSubtreeIfNeeded()
    }
    private func alert(_ title:String,_ msg:String) { let a=NSAlert(); a.messageText=title;a.informativeText=msg;a.runModal() }
    private func consent() -> Bool { let a=NSAlert(); a.messageText="Ready for your scene?"; a.informativeText="We record 24 seconds locally and show your finished edit on the selected display. No face identification or uploads. Your edit and a recovery recording are saved locally until deleted. You may ask us to delete the session."; let box = NSStackView()
        box.orientation = .vertical
        box.alignment = .leading
        box.addArrangedSubview(NSTextField(labelWithString:"Random celebrity draw after your film (not facial similarity)"))
        let choice = NSPopUpButton(frame:.zero,pullsDown:false)
        choice.addItems(withTitles:["Men","Women","Anyone"])
        box.addArrangedSubview(choice)
        a.accessoryView = box
        a.addButton(withTitle:"Agree"); a.addButton(withTitle:"Cancel")
        guard a.runModal() == .alertFirstButtonReturn else { return false }
        celebrityPool = choice.indexOfSelectedItem
        return true }
    private func refreshCameras() { let prior=cameraList.selectedItem?.representedObject as? String; devices=NativeCamera.devices(); cameraList.removeAllItems(); cameraList.addItem(withTitle:"Automatic — prefer MacBook camera"); for d in devices { cameraList.addItem(withTitle:d.localizedName); cameraList.lastItem?.representedObject=d.uniqueID }; if let id=prior,let i=devices.firstIndex(where:{$0.uniqueID==id}) { cameraList.selectItem(at:i+1) } }
    @objc private func cameraChoice() { updateHealth() }
    private func id(_ s:NSScreen)->UInt32 { (s.deviceDescription[NSDeviceDescriptionKey("NSScreenNumber")] as? NSNumber)?.uint32Value ?? 0 }
    private func refreshScreens() { let previous=displayList.selectedItem?.representedObject as? NSNumber; screens=NSScreen.screens; displayList.removeAllItems();displayList.addItem(withTitle:"Mac only — operator playback"); for s in screens { if CGDisplayIsBuiltin(id(s)) == 0 && screens.count>1 { displayList.addItem(withTitle:"Audience — \(s.localizedName)");displayList.lastItem?.representedObject=NSNumber(value:id(s)) } }; if let prev=previous,let i=displayList.itemArray.firstIndex(where:{($0.representedObject as? NSNumber)==prev}) { displayList.selectItem(at:i) } else if displayList.numberOfItems>1 && !manuallyMacOnly { displayList.selectItem(at:1) } else { displayList.selectItem(at:0) }; displayChoice() }
    @objc private func screenChanged() { refreshScreens(); if !busy { refreshCameras() }; updateHealth() }
    @objc private func displayChoice() {
        audiencePlayer?.pause();audiencePlayer=nil
        if let v=displayList.selectedItem?.representedObject as? NSNumber,let screen=screens.first(where:{id($0)==v.uint32Value}) {
            projected=true;audience.show(on:screen)
            if phase=="playing",let p=player,let u=currentOutput { attachAudience(u,at:p.currentTime(),playing:p.rate != 0 || p.timeControlStatus == .waitingToPlayAtSpecifiedRate) }
            else if phase=="match" { audience.reveal(stage.stringValue,matchDetail) }
            else if phase=="recording",lastPrompt>=0 { audience.guide(prompts[lastPrompt],step:lastPrompt+1) }
            else if phase=="countdown" { audience.status("Step into the frame.","") }
            else { audience.status(busy ? "Creating your edit." : "Everyone deserves an edit.","") }
        } else { projected=false;audience.close() }
        updateHealth()
    }
    private func attachAudience(_ url:URL, at time:CMTime, playing:Bool) {
        audiencePlayer?.pause();let p=AVPlayer(url:url);p.isMuted=true;audiencePlayer=p;audience.play(p)
        if time.seconds.isFinite && time.seconds>0.05 { p.seek(to:time,toleranceBefore:.zero,toleranceAfter:.zero){[weak self,weak p] _ in DispatchQueue.main.async { if playing,let self=self,let p=p,self.audiencePlayer === p { p.play() } }} }
        else if playing { p.play() }
    }
    private func updateHealth(_ message:String?=nil) { let auth=AVCaptureDevice.authorizationStatus(for:.video); let cam=auth == .authorized ? "allowed" : auth == .notDetermined ? "permission needed" : "denied"; let count=(try? fm.contentsOfDirectory(at:library,includingPropertiesForKeys:nil))?.filter{["mp3","wav","m4a","aac","flac","ogg","mp4"].contains($0.pathExtension.lowercased())}.count ?? 0; health.stringValue=(message ?? (engineReady ? "ENGINE READY" : "ENGINE CHECK REQUIRED"))+"  ·  Camera: \(cam)  ·  Music: \(count) files  ·  Display: \(projected ? "external" : "Mac")" }
    private func environment()->[String:String] { var env=ProcessInfo.processInfo.environment; env["PATH"]="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:"+(env["PATH"] ?? "");env["PYTHONUNBUFFERED"]="1";return env }
    @objc private func diagnostics() { if busy || diagnosticRunning{return};diagnosticRunning=true;refreshCameras(); engineReady=false; updateControls();updateHealth("CHECKING ENGINE & MUSIC");timerLabel.stringValue="Preparing the studio…"; let p=Process();p.executableURL=python;p.arguments=[resources.appendingPathComponent("engine/diagnostics.py").path,library.path,root.appendingPathComponent("cache").path];p.environment=environment();let pipe=Pipe();p.standardOutput=pipe;p.standardError=pipe; p.terminationHandler={ [weak self] task in let raw=pipe.fileHandleForReading.readDataToEndOfFile();let msg=String(data:raw,encoding:.utf8) ?? "Unknown diagnostic result";DispatchQueue.main.async { guard let self=self else{return};self.diagnosticRunning=false;self.engineReady=task.terminationStatus==0; self.updateHealth(self.engineReady ? "ENGINE READY" : "ENGINE ERROR"); self.lastDiagnostic=msg.trimmingCharacters(in:.whitespacesAndNewlines);self.details.stringValue=self.engineReady ? "" : self.lastDiagnostic;self.timerLabel.stringValue=self.engineReady ? "" : "Studio setup required";self.updateControls() } };do{try p.run()}catch{diagnosticRunning=false;updateHealth("INSTALLATION INCOMPLETE");lastDiagnostic="Run install.command again: \(error.localizedDescription)";timerLabel.stringValue="Studio setup required — see ⋯";updateControls()} }
    @objc private func cameraSettings(){ if let u=URL(string:"x-apple.systempreferences:com.apple.preference.security?Privacy_Camera"){NSWorkspace.shared.open(u)} }
    @objc private func openMusicFolder(){ NSWorkspace.shared.open(library) }
    @objc private func openOutputs(){ NSWorkspace.shared.open(outputs) }
    private func stopPlayback(){ playbackGeneration=UUID();playbackCheck?.invalidate();playbackCheck=nil;startPlaybackTimer?.invalidate();startPlaybackTimer=nil;player?.pause();audiencePlayer?.pause();audiencePlayer=nil; if let o=endObserver{NotificationCenter.default.removeObserver(o)};endObserver=nil;player=nil;media.show(nil);audience.surface.show(nil) }
    private func clearForSession(){ stopPlayback();timer?.invalidate();timer=nil;currentOutput=nil;sessionFiles.removeAll();lastInput=nil;lastOwnedInput=false;captureURL=nil;lastLog=nil;cancelled=false;lastPrompt = -1;progress.doubleValue=0;details.stringValue="" }
    @objc private func start(){guard !busy,engineReady,consent() else{return};clearForSession();setPhase("opening");stage.stringValue="Opening the camera.";sub.stringValue="";isCameraOpening=true;let selection=cameraList.selectedItem?.representedObject as? String;camera.prepare(deviceID:selection){[weak self] result in guard let self=self else{return};self.isCameraOpening=false;switch result{case .failure(let e):self.fail(e.localizedDescription);case .success: self.countdown()}} }
    private func countdown(){ eyebrow.stringValue="THE SHOOT"; let l=AVCaptureVideoPreviewLayer(session:camera.session);l.videoGravity = .resizeAspectFill;if let c=l.connection,c.isVideoMirroringSupported{c.automaticallyAdjustsVideoMirroring=false;c.isVideoMirrored=true};media.show(l);setPhase("countdown");stage.stringValue="Step into the frame.";sub.stringValue="";startedAt=Date();timerLabel.stringValue="3";audience.status("Step into the frame.","");timer=Timer.scheduledTimer(withTimeInterval:0.1,repeats:true){[weak self] t in DispatchQueue.main.async { guard let self=self,self.phase=="countdown" else{t.invalidate();return};let left=3-Date().timeIntervalSince(self.startedAt);if left<=0{t.invalidate();self.timer=nil;self.beginRecording()}else{self.timerLabel.stringValue="Starting in \(Int(ceil(left)))…"}}} }
    private func beginRecording(){guard phase=="countdown" else{return};let u=captures.appendingPathComponent(UUID().uuidString+".mov");captureURL=u;sessionFiles.insert(u);isStartingRecording=true;setPhase("finishing");stage.stringValue="STARTING RECORDING"; camera.onStarted={[weak self] in guard let self=self else{return};self.isStartingRecording=false;self.setPhase("recording");self.startedAt=Date();self.eyebrow.stringValue="TAKE 01";self.lastPrompt = -1;self.applyPose(0);self.timer=Timer.scheduledTimer(withTimeInterval:0.1,repeats:true){[weak self] t in DispatchQueue.main.async { self?.captureTick(t) }}}; camera.record(to:u){[weak self] result in guard let self=self else{return};self.timer?.invalidate();self.timer=nil;self.media.show(nil);self.isStartingRecording=false;if self.cancelled{try? fm.removeItem(at:u);self.setPhase("ready");self.resetText();return};switch result{case .success(let url):self.render(url,owned:true);case .failure(let e):self.lastInput=fm.fileExists(atPath:u.path) ? u:nil;self.lastOwnedInput=self.lastInput != nil;self.fail(e.localizedDescription)}} }
    private func applyPose(_ i:Int) {
        guard i != lastPrompt else{return};lastPrompt=i;let pose=prompts[i]
        stage.stringValue=pose.en;sub.stringValue="";poseArt.image=NSImage(contentsOf:resources.appendingPathComponent("poses/\(pose.illustration).png"))
        if projected { audience.guide(pose,step:i+1) }
    }
    private func captureTick(_ t:Timer){
        guard phase=="recording" else{t.invalidate();return};let elapsed=Date().timeIntervalSince(startedAt);let remaining=max(0,24-elapsed);let i=min(prompts.count-1,max(0,Int(elapsed/4)));applyPose(i)
        timerLabel.stringValue="\(i+1) / 6    ·    \(Int(ceil(remaining)))s";progress.doubleValue=min(100,elapsed/24*100)
        if remaining<=0{t.invalidate();timer=nil;setPhase("finishing");stage.stringValue="That’s a wrap.";sub.stringValue="";camera.stop()}
    }
    @objc private func cancelCapture(){guard ["countdown","recording"].contains(phase) else{return};cancelled=true;timer?.invalidate();timer=nil;if phase=="countdown"{camera.shutdown();media.show(nil);setPhase("ready");resetText()}else{setPhase("finishing");camera.stop()} }
    @objc private func importVideo(){guard !busy,engineReady,consent() else{return};let p=NSOpenPanel();p.allowedFileTypes=["mov","mp4","m4v","webm","avi","mkv"];p.allowsMultipleSelection=false;p.canChooseDirectories=false;if p.runModal() == .OK,let u=p.url{clearForSession();render(u,owned:false)} }
    @objc private func retry(){guard !busy,let u=lastInput,fm.fileExists(atPath:u.path),engineReady else{return};stopPlayback();render(u,owned:lastOwnedInput)}
    private func render(_ input:URL,owned:Bool){
        lastInput=input;lastOwnedInput=owned;camera.shutdown();media.show(nil);setPhase("rendering");eyebrow.stringValue="IN THE CUT";stage.stringValue="Creating your edit.";sub.stringValue="";timerLabel.stringValue="Analyzing footage";progress.doubleValue=5;audience.status("Creating your edit.","")
        let stamp=ISO8601DateFormatter().string(from:Date()).replacingOccurrences(of:":",with:"-");let dest=outputs.appendingPathComponent("MOGG_"+stamp+"_"+String(UUID().uuidString.prefix(6))+".mp4");currentOutput=dest
        sessionFiles.formUnion([dest,dest.deletingPathExtension().appendingPathExtension("json"),dest.deletingPathExtension().appendingPathExtension("log"),dest.deletingPathExtension().appendingPathExtension("partial.mp4"),dest.deletingLastPathComponent().appendingPathComponent(dest.deletingPathExtension().lastPathComponent+"_source.mp4")])
        let logfile=dest.deletingPathExtension().appendingPathExtension("log");lastLog=logfile;fm.createFile(atPath:logfile.path,contents:nil);logTail="";logLines=[]
        do{let writer=try FileHandle(forWritingTo:logfile);let reader=try FileHandle(forReadingFrom:logfile);logHandle=reader;let task=Process();task.executableURL=python;task.currentDirectoryURL=root;var args=[resources.appendingPathComponent("engine/mogg.py").path,"--video",input.path,"--portrait","--save-portrait","--output",dest.path,"--library",library.path,"--history",outputs.path,"--cache",root.appendingPathComponent("cache").path,"--no-open"];if flashes.state != .on{args.append("--no-flash")};if owned && input.path.hasPrefix(captures.path+"/"){args.append("--mirror")};task.arguments=args;task.environment=environment();task.standardOutput=writer;task.standardError=writer;process=task
            task.terminationHandler={ [weak self] task in DispatchQueue.main.async { guard let self=self else{return};try? writer.close();self.readLog();self.polling?.invalidate();self.polling=nil;try? self.logHandle?.close();self.logHandle=nil;self.process=nil;if task.terminationStatus==0, fm.fileExists(atPath:dest.path){self.finished(dest,input:input,owned:owned)}else{self.fail(self.logLines.suffix(4).joined(separator:"\n"))} } }
            try task.run();polling=Timer.scheduledTimer(withTimeInterval:0.3,repeats:true){[weak self] _ in DispatchQueue.main.async { self?.readLog() }}
        }catch{process=nil;try? logHandle?.close();logHandle=nil;fail(error.localizedDescription)}
    }
    private func readLog(){
        guard let h=logHandle,let d=try? h.readToEnd(),!d.isEmpty,let chunk=String(data:d,encoding:.utf8) else{return};logTail+=chunk;let lines=logTail.components(separatedBy:"\n");logTail=lines.last ?? ""
        for line in lines.dropLast(){logLines.append(line);if logLines.count>100{logLines.removeFirst()}
            if line.contains("[VIDEO INSPECTOR]"){timerLabel.stringValue="Finding your best moments";progress.doubleValue=12}
            if line.contains("[AESTHETIC ANALYST]"){progress.doubleValue=20}
            if line.contains("[MUSIC DIRECTOR]"){timerLabel.stringValue="Finding your soundtrack";progress.doubleValue=27}
            if line.contains("[CREATIVE DIRECTOR]"){timerLabel.stringValue="Composing the edit";progress.doubleValue=34}
            if line.contains("[RENDER ENGINE]"){if let r=line.range(of:"[0-9]+%",options:.regularExpression),let n=Double(line[r].dropLast()){progress.doubleValue=35+n*0.60};timerLabel.stringValue="Rendering  /  \(Int(progress.doubleValue))%";if projected{audience.status("Creating your edit.","Rendering · \(Int(progress.doubleValue))%")}}
            if line.contains("[QUALITY CONTROLLER]"){progress.doubleValue=98;timerLabel.stringValue="Final quality check"}
        }
    }
    private func finished(_ dest:URL,input:URL,owned:Bool){
        let recovery=dest.deletingLastPathComponent().appendingPathComponent(dest.deletingPathExtension().lastPathComponent+"_source.mp4")
        if fm.fileExists(atPath:recovery.path){if owned,input.path.hasPrefix(captures.path+"/"){try? fm.removeItem(at:input)};lastInput=recovery;lastOwnedInput=true}
        let report=dest.deletingPathExtension().appendingPathExtension("json");let data=(try? Data(contentsOf:report)).flatMap{try? JSONSerialization.jsonObject(with:$0)} as? [String:Any];let match=data?["match"] as? [String:Any];let profile=match?["profile"] as? String ?? "Your cinematic style";
        let men = ["Jackie Chan", "Brad Pitt", "Bradley Cooper", "Henry Cavill", "Francisco Lachowski", "Cristiano Ronaldo", "Lionel Messi", "Neymar"]
        let women = ["Adriana Lima", "Angelina Jolie", "Scarlett Johansson", "Taylor Swift"]
        revealNames = (celebrityPool == 0 ? men : celebrityPool == 1 ? women : men + women).shuffled()
        revealNames = Array(revealNames.prefix(5))
        matchTitle = revealNames.last ?? "Your celebrity draw"
        matchDetail = "Celebrity draw · " + profile
        play(dest)
    }
    private func showCelebrityDraw() {
        stopPlayback()
        setPhase("match")
        eyebrow.stringValue = "YOUR CELEBRITY DRAW"
        sub.stringValue = matchDetail
        timerLabel.stringValue = ""
        var index = 0
        func advance() {
            let name = revealNames[index]
            stage.stringValue = name
            if index == revealNames.count-1 {
                revealPhoto.show(name)
                audience.reveal(name,matchDetail)
            } else {
                audience.status(name,matchDetail)
            }
            index += 1
        }
        guard !revealNames.isEmpty else { return }
        advance()
        timer?.invalidate()
        timer = Timer.scheduledTimer(withTimeInterval:0.18,repeats:true) { [weak self] tick in
            DispatchQueue.main.async {
                guard let self=self, self.phase=="match", index<self.revealNames.count else { tick.invalidate();return }
                advance()
                if index==self.revealNames.count { tick.invalidate() }
            }
        }
    }
    private func attachLocal(_ p:AVPlayer){let l=AVPlayerLayer(player:p);l.videoGravity = .resizeAspect;media.show(l)}
    private func play(_ u:URL){
        stopPlayback();let p=AVPlayer(url:u);player=p;setPhase("playing");eyebrow.stringValue="THE PREMIERE";stage.stringValue="Your film.";sub.stringValue="";timerLabel.stringValue="Now playing"
        // Each display gets a distinct AVPlayer. Only the operator player emits audio.
        attachLocal(p);if projected{attachAudience(u,at:.zero,playing:false)};let gen=playbackGeneration
        endObserver=NotificationCenter.default.addObserver(forName:.AVPlayerItemDidPlayToEndTime,object:p.currentItem,queue:.main){[weak self] _ in DispatchQueue.main.async { guard let self=self,self.playbackGeneration==gen else{return};self.showCelebrityDraw() }}
        let begin=Date()
        startPlaybackTimer=Timer.scheduledTimer(withTimeInterval:0.1,repeats:true){[weak self,weak p] t in DispatchQueue.main.async {
            guard let self=self,let p=p,self.playbackGeneration==gen else{t.invalidate();return}
            let q=self.audiencePlayer;let ready=p.currentItem?.status == .readyToPlay && (q == nil || q?.currentItem?.status == .readyToPlay)
            if ready || Date().timeIntervalSince(begin)>2 {
                t.invalidate();self.startPlaybackTimer=nil
                if ready,let q=q { p.automaticallyWaitsToMinimizeStalling=false;q.automaticallyWaitsToMinimizeStalling=false;let host=CMTimeAdd(CMClockGetTime(CMClockGetHostTimeClock()),CMTime(seconds:0.25,preferredTimescale:600));p.setRate(1,time:.zero,atHostTime:host);q.setRate(1,time:.zero,atHostTime:host) }
                else { p.play();q?.play() }
            }
        }}
        playbackCheck=Timer.scheduledTimer(withTimeInterval:1,repeats:true){[weak self,weak p] t in DispatchQueue.main.async {
            guard let self=self,let p=p,self.playbackGeneration==gen else{t.invalidate();return}
            if p.currentItem?.status == .failed { self.timerLabel.stringValue="Playback failed — use ⋯ → Open finished edit.";t.invalidate();return }
            if p.currentTime().seconds>3 && !self.media.videoReady { self.timerLabel.stringValue="Video not visible? Open finished edit from ⋯." }
            if p.rate>0,let q=self.audiencePlayer,q.currentItem?.status == .readyToPlay,abs(q.currentTime().seconds-p.currentTime().seconds)>0.30 { q.seek(to:p.currentTime(),toleranceBefore:.zero,toleranceAfter:.zero) }
            if p.rate==0 && self.startPlaybackTimer==nil && p.currentTime().seconds>2 { t.invalidate() }
        }}
    }
    @objc private func replay(){guard !busy,let u=currentOutput,fm.fileExists(atPath:u.path) else{return};timer?.invalidate();play(u)}
    @objc private func next(){guard !busy else{return};clearForSession();setPhase("ready");resetText()}
    private func resetText(){eyebrow.stringValue="THE CULT OF APPEARANCE";stage.stringValue="Everyone deserves an edit.";sub.stringValue="";timerLabel.stringValue="";progress.doubleValue=0;details.stringValue="";audience.status("Everyone deserves an edit.","");updateHealth();updateControls()}
    private func fail(_ msg:String){timer?.invalidate();timer=nil;camera.shutdown();media.show(nil);setPhase("error");stage.stringValue="Let’s try again.";sub.stringValue="See the recovery options below.";details.stringValue=msg.isEmpty ? "The render did not finish. Check the output log." : msg;timerLabel.stringValue="Use ⋯ for recovery options.";audience.status("MOGG AI","Preparing the next experience.");updateHealth();updateControls()}
    @objc private func deleteSession(){guard !busy else{return};let a=NSAlert();a.messageText="Delete this session?";a.informativeText="Removes this participant’s current session files, including retry attempts, recovery portrait, reports and logs. Imported originals and other participants’ sessions stay untouched.";a.addButton(withTitle:"Delete");a.addButton(withTitle:"Cancel");guard a.runModal() == .alertFirstButtonReturn else{return};stopPlayback();var files=Array(sessionFiles);if let o=currentOutput{files += [o,o.deletingPathExtension().appendingPathExtension("json"),o.deletingPathExtension().appendingPathExtension("log"),o.deletingPathExtension().appendingPathExtension("partial.mp4"),o.deletingLastPathComponent().appendingPathComponent(o.deletingPathExtension().lastPathComponent+"_source.mp4")]};if lastOwnedInput,let u=lastInput{files.append(u)};var errors:[String]=[];for u in Set(files) where u.path.hasPrefix(root.path+"/") && fm.fileExists(atPath:u.path){do{try fm.removeItem(at:u)}catch{errors.append(u.lastPathComponent)}};if !errors.isEmpty{alert("Some files could not be deleted",errors.joined(separator:", "))};next()}
}
@main struct MOGGApp {
    @MainActor static func main() {
        let app=NSApplication.shared
        let delegate=Operator()
        app.delegate=delegate
        app.setActivationPolicy(.regular)
        let menu = NSMenu()
        let applicationItem = NSMenuItem(title: "MOGG AI", action: nil, keyEquivalent: ""); menu.addItem(applicationItem)
        let applicationMenu = NSMenu(title: "MOGG AI")
        let settings = NSMenuItem(title:"Settings…",action:#selector(Operator.showSettings),keyEquivalent:",");settings.target=delegate;applicationMenu.addItem(settings);applicationMenu.addItem(.separator())
        applicationMenu.addItem(withTitle: "Quit MOGG AI", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        applicationItem.submenu = applicationMenu
        app.mainMenu = menu
        withExtendedLifetime(delegate) { app.run() }
    }
}
