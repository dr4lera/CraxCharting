import AppKit
import Security

let serviceName = "net.rockstvr.CraxScanner.sync"
let accountName = "scanner-sftp"
if CommandLine.arguments.contains("--keychain-write") {
    let password = FileHandle.standardInput.readDataToEndOfFile()
    let base: [String: Any] = [kSecClass as String:kSecClassGenericPassword,kSecAttrService as String:serviceName,kSecAttrAccount as String:accountName]
    SecItemDelete(base as CFDictionary)
    var item=base;item[kSecValueData as String]=password;item[kSecAttrAccessible as String]=kSecAttrAccessibleAfterFirstUnlock
    exit(SecItemAdd(item as CFDictionary,nil)==errSecSuccess ? 0 : 1)
}
if CommandLine.arguments.contains("--keychain-read") {
    let query: [String: Any] = [kSecClass as String:kSecClassGenericPassword,kSecAttrService as String:serviceName,kSecAttrAccount as String:accountName,kSecReturnData as String:true,kSecMatchLimit as String:kSecMatchLimitOne]
    var result: CFTypeRef?
    if SecItemCopyMatching(query as CFDictionary,&result)==errSecSuccess, let data=result as? Data {FileHandle.standardOutput.write(data);exit(0)}
    exit(1)
}

func safariAllowed(_ value:String)->Bool {
    guard let u=URLComponents(string:value),u.scheme=="https",u.user==nil,u.password==nil,u.port==nil,let host=u.host else{return false}
    let paths:[String:[String]]=["www.ebay.com":["/sh/research","/sch/i.html"],"ebay.com":["/sh/research","/sch/i.html"],"www.mercari.com":["/search/","/us/shop/","/us/item/"],"mercari.com":["/search/","/us/shop/","/us/item/"],"www.depop.com":["/search/","/products/"],"depop.com":["/search/","/products/"]]
    return paths[host]?.contains(where:{u.path.hasPrefix($0)}) ?? false
}
func appleQuote(_ value:String)->String {"\""+value.replacingOccurrences(of:"\\",with:"\\\\").replacingOccurrences(of:"\"",with:"\\\"")+"\""}
func safariScript(_ text:String)->String? {
    var error:NSDictionary?
    let result=NSAppleScript(source:text)?.executeAndReturnError(&error)
    if let error=error {FileHandle.standardError.write(Data("Safari automation needs permission or a readable page (\(error[NSAppleScript.errorNumber] ?? "error")).".utf8));return nil}
    return result?.stringValue ?? ""
}
func safariOperation(_ command:String,_ args:[String])->String? {
    var code=""
    if command=="--safari-create",let url=args.first,safariAllowed(url) {
        code="tell application \"Safari\"\nmake new document with properties {URL:"+appleQuote(url)+"}\nreturn id of front window\nend tell"
    }else if args.count>=1,let id=Int(args[0]) {
        let window="window id \(id)"
        if command=="--safari-navigate",args.count==2,safariAllowed(args[1]) {code="tell application \"Safari\" to set URL of current tab of \(window) to "+appleQuote(args[1])}
        else {
            let check="tell application \"Safari\" to get URL of current tab of \(window)"
            guard let current=safariScript(check),safariAllowed(current) else{return nil}
            if command=="--safari-close" {code="tell application \"Safari\"\nif (count of tabs of \(window)) is 1 then close \(window)\nend tell"}
            else if ["--safari-text","--safari-source","--safari-url"].contains(command) {let property=command=="--safari-text" ? "text" : command=="--safari-source" ? "source" : "URL";code="tell application \"Safari\" to get \(property) of current tab of \(window)"}
        }
    }
    guard !code.isEmpty else{return nil}
    return safariScript(code)
}
if let command=CommandLine.arguments.dropFirst().first,command.hasPrefix("--safari-") {
    guard let output=safariOperation(command,Array(CommandLine.arguments.dropFirst(2))) else{exit(2)}
    FileHandle.standardOutput.write(Data(output.utf8));exit(0)
}

final class ScannerApp: NSObject, NSApplicationDelegate {
    let folder=FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/CraxScanner")
    var statusItem:NSStatusItem!;var window:NSWindow!;var text:NSTextView!;var process:Process?;var timer:Timer?;var indicator:NSProgressIndicator!;var quitting=false;var bridgeTimer:Timer?
    func applicationDidFinishLaunching(_ notification:Notification) {
        try? FileManager.default.createDirectory(at:folder,withIntermediateDirectories:true)
        statusItem=NSStatusBar.system.statusItem(withLength:NSStatusItem.variableLength)
        statusItem.button?.title="CRAX";statusItem.button?.toolTip="CraxScanner — no AI usage"
        let menu=NSMenu()
        for (title,action) in [("Scanner status",#selector(showWindow)),("Scan now",#selector(scanNow)),("Open scanner browser",#selector(openBrowser)),("Schedule…",#selector(schedule)),("Pause / resume",#selector(togglePause)),("Show files and logs",#selector(showFiles)),("Open CraxCharting",#selector(openSite)),("Quit until next sign-in",#selector(quit))] {
            let item=NSMenuItem(title:title,action:action,keyEquivalent:"");item.target=self;menu.addItem(item)
        }
        statusItem.menu=menu
        try? FileManager.default.createDirectory(at:folder.appendingPathComponent("bridge"),withIntermediateDirectories:true,attributes:[.posixPermissions:0o700])
        bridgeTimer=Timer.scheduledTimer(withTimeInterval:0.25,repeats:true){[weak self] _ in self?.bridgeRequests()}
        buildWindow();startWorker();refresh()
        timer=Timer.scheduledTimer(withTimeInterval:3,repeats:true){[weak self] _ in self?.refresh()}
        if !CommandLine.arguments.contains("--background"){showWindow()}
    }
    func bridgeRequests() {
        let dir=folder.appendingPathComponent("bridge")
        for file in (try? FileManager.default.contentsOfDirectory(at:dir,includingPropertiesForKeys:nil)) ?? [] where file.pathExtension=="request" {
            guard let data=try? Data(contentsOf:file),let request=try? JSONSerialization.jsonObject(with:data) as? [String:Any],let action=request["action"] as? String,let args=request["args"] as? [String],let created=request["created"] as? Double else{try? FileManager.default.removeItem(at:file);continue}
            try? FileManager.default.removeItem(at:file)
            if Date().timeIntervalSince1970-created>100 {continue}
            let output=safariOperation("--safari-"+action,args)
            let response:[String:Any]=output.map{["ok":true,"output":$0]} ?? ["ok":false,"error":"Safari access unavailable. Allow CraxScanner in System Settings > Privacy & Security > Automation."]
            if let encoded=try? JSONSerialization.data(withJSONObject:response) {try? encoded.write(to:file.deletingPathExtension().appendingPathExtension("response"),options:.atomic)}
        }
    }
    func buildWindow() {
        window=NSWindow(contentRect:NSRect(x:0,y:0,width:640,height:500),styleMask:[.titled,.closable,.miniaturizable,.resizable],backing:.buffered,defer:false)
        window.title="CraxScanner";window.center();window.isReleasedWhenClosed=false
        let root=NSView();window.contentView=root
        let heading=NSTextField(labelWithString:"CRAX SCANNER");heading.font = .boldSystemFont(ofSize:25)
        let sub=NSTextField(labelWithString:"Scheduled Python scans. Zero AI calls or Codex credits.");sub.textColor = .secondaryLabelColor
        let scroll=NSScrollView();scroll.hasVerticalScroller=true;text=NSTextView();text.isEditable=false;text.font = .monospacedSystemFont(ofSize:12,weight:.regular);scroll.documentView=text
        let controls=NSStackView();controls.orientation = .horizontal;controls.spacing=8
        for (name,action) in [("Scan now",#selector(scanNow)),("Scanner browser",#selector(openBrowser)),("Schedule",#selector(schedule)),("Files",#selector(showFiles))] {let b=NSButton(title:name,target:self,action:action);controls.addArrangedSubview(b)}
        indicator=NSProgressIndicator();indicator.style = .spinning;indicator.controlSize = .small;controls.addArrangedSubview(indicator)
        for view in [heading,sub,scroll,controls] {view.translatesAutoresizingMaskIntoConstraints=false;root.addSubview(view)}
        NSLayoutConstraint.activate([heading.topAnchor.constraint(equalTo:root.topAnchor,constant:22),heading.leadingAnchor.constraint(equalTo:root.leadingAnchor,constant:22),sub.topAnchor.constraint(equalTo:heading.bottomAnchor,constant:8),sub.leadingAnchor.constraint(equalTo:heading.leadingAnchor),scroll.topAnchor.constraint(equalTo:sub.bottomAnchor,constant:20),scroll.leadingAnchor.constraint(equalTo:heading.leadingAnchor),scroll.trailingAnchor.constraint(equalTo:root.trailingAnchor,constant:-22),scroll.bottomAnchor.constraint(equalTo:controls.topAnchor,constant:-18),controls.leadingAnchor.constraint(equalTo:heading.leadingAnchor),controls.bottomAnchor.constraint(equalTo:root.bottomAnchor,constant:-20)])
    }
    func resources()->URL {Bundle.main.resourceURL!}
    func startWorker() {
        let task=Process();task.executableURL=resources().appendingPathComponent("portable-python/bin/python3");task.arguments=[resources().appendingPathComponent("worker/service.py").path]
        var env=ProcessInfo.processInfo.environment;env["PLAYWRIGHT_BROWSERS_PATH"]=resources().appendingPathComponent("browsers").path;env["PYTHONPYCACHEPREFIX"]=folder.appendingPathComponent("cache").path;env["PYTHONUNBUFFERED"]="1";env["CRAX_PARENT_PID"]=String(ProcessInfo.processInfo.processIdentifier);task.environment=env
        let log=folder.appendingPathComponent("worker.log");if !FileManager.default.fileExists(atPath:log.path){FileManager.default.createFile(atPath:log.path,contents:nil)}
        if let handle=try? FileHandle(forWritingTo:log){try? handle.seekToEnd();task.standardOutput=handle;task.standardError=handle}
        task.terminationHandler={[weak self] p in DispatchQueue.main.async {guard let self=self else{return};if !self.quitting {self.process=nil;DispatchQueue.main.asyncAfter(deadline:.now()+15){[weak self] in if let self=self,!self.quitting,self.process==nil {self.startWorker()}};self.text.string="Worker stopped (\(p.terminationStatus)). See worker.log in Files."}}}
        do {try task.run();process=task}catch {text.string="Unable to start Python: \(error.localizedDescription)"}
    }
    func json(_ name:String)->[String:Any] {guard let data=try? Data(contentsOf:folder.appendingPathComponent(name)),let value=try? JSONSerialization.jsonObject(with:data) as? [String:Any] else{return [:]};return value}
    func save(_ name:String,_ value:[String:Any]) {if let data=try? JSONSerialization.data(withJSONObject:value,options:[.prettyPrinted,.sortedKeys]) {try? data.write(to:folder.appendingPathComponent(name),options:.atomic)}}
    func flag(_ name:String) {try? Data("requested".utf8).write(to:folder.appendingPathComponent(name),options:.atomic)}
    @objc func refresh() {
        let s=json("status.json"),config=json("settings.json");var lines=["Status: \(s["phase"] ?? "Starting…")","Schedule: \((config["times"] as? [String] ?? ["00:15","06:15","12:15","18:15"]).joined(separator:", ")) — New York time","Enabled: \(config["enabled"] as? Bool ?? true ? "Yes" : "Paused")","Last completed: \(s["lastCompletedAt"] ?? "No completed scan yet")","Sync: \(s["sync"] ?? "Waiting for first scan")","AI calls: 0",""]
        if let sources=s["sources"] as? [String:[String:Any]] {for name in sources.keys.sorted(){let row=sources[name]!;lines.append("\(name): \(row["status"] ?? "Waiting")");if let error=row["error"] as? String,!error.isEmpty {lines.append("  \(error)")}}}
        if let error=s["error"] as? String {lines.append(error)}
        lines += ["","Mercari / Depop discoveries are review candidates.","They do not alter market prices until approved.","Safari is used for eBay and blocked search pages.","Scans can open a browser window briefly. Sleep delays scans.","Quitting stops scans until the app is reopened or next sign-in."]
        text.string=lines.joined(separator:"\n")
        if s["running"] as? Bool == true {indicator.startAnimation(nil)}else{indicator.stopAnimation(nil)}
    }
    @objc func showWindow(){NSApp.activate(ignoringOtherApps:true);window.makeKeyAndOrderFront(nil);refresh()}
    @objc func scanNow(){flag("scan-now.flag");showWindow()}
    @objc func openBrowser(){flag("open-browser.flag");showWindow()}
    @objc func showFiles(){NSWorkspace.shared.open(folder)}
    @objc func openSite(){NSWorkspace.shared.open(URL(string:"https://dr4lera.github.io/CraxCharting/")!)}
    @objc func togglePause(){var c=json("settings.json");c["enabled"] = !(c["enabled"] as? Bool ?? true);save("settings.json",c);refresh()}
    @objc func schedule(){let alert=NSAlert();alert.messageText="Daily scan times";alert.informativeText="New York time, HH:MM separated by commas. Runs once after a missed scheduled time when awake.";let field=NSTextField(frame:NSRect(x:0,y:0,width:350,height:26));field.stringValue=(json("settings.json")["times"] as? [String] ?? ["00:15","06:15","12:15","18:15"]).joined(separator:", ");alert.accessoryView=field;alert.addButton(withTitle:"Save");alert.addButton(withTitle:"Cancel");if alert.runModal() == .alertFirstButtonReturn {let values=field.stringValue.split(separator:",").map{$0.trimmingCharacters(in:.whitespaces)};if !values.isEmpty && values.allSatisfy({$0.range(of:"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$",options:.regularExpression) != nil}) {var c=json("settings.json");c["times"]=Array(Set(values)).sorted();save("settings.json",c)}else{let error=NSAlert();error.messageText="Use times such as 00:15, 06:15, 12:15, 18:15";error.runModal()}};refresh()}
    @objc func quit(){quitting=true;process?.terminate();NSApp.terminate(nil)}
    func applicationShouldHandleReopen(_ sender:NSApplication,hasVisibleWindows flag:Bool)->Bool {showWindow();return true}
    func applicationWillTerminate(_ notification:Notification){quitting=true;process?.terminate()}
}
let app=NSApplication.shared;let delegate=ScannerApp();app.delegate=delegate;app.setActivationPolicy(.accessory);app.run()
