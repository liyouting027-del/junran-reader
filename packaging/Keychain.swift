import Foundation
import Security

// Only an opaque payload crosses the private stdin/stdout pipes. No key in argv.
let args = CommandLine.arguments
guard args.count == 3, args[2].range(of: "^[a-f0-9]{64}$", options: .regularExpression) != nil else { exit(2) }
let query: [String: Any] = [
    kSecClass as String: kSecClassGenericPassword,
    kSecAttrService as String: "local.junran.reader.api.v1",
    kSecAttrAccount as String: args[2]
]
var status: OSStatus
switch args[1] {
case "load", "exists":
    var match = query
    match[kSecMatchLimit as String] = kSecMatchLimitOne
    if args[1] == "load" {match[kSecReturnData as String] = true}
    else {match[kSecReturnAttributes as String] = true}
    var result: CFTypeRef?
    status = SecItemCopyMatching(match as CFDictionary, &result)
    if status == errSecSuccess && args[1] == "load" {
        guard let data = result as? Data else {exit(4)}
        FileHandle.standardOutput.write(data)
    }
case "store":
    let data = FileHandle.standardInput.readDataToEndOfFile()
    guard !data.isEmpty && data.count <= 2560 else {exit(2)}
    let fields: [String:Any] = [
        kSecAttrLabel as String:"俊然阅读器 API Key · " + String(args[2].prefix(8)),
        kSecValueData as String:data
    ]
    status = SecItemUpdate(query as CFDictionary, fields as CFDictionary)
    if status == errSecItemNotFound {
        status = SecItemAdd(query.merging(fields) { _,v in v } as CFDictionary,nil)
    }
case "delete":
    status = SecItemDelete(query as CFDictionary)
default: exit(2)
}
if status == errSecItemNotFound { exit(3) }
if status != errSecSuccess { exit(4) }
