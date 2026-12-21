import Foundation
import AhiCore

/// Real transport for `AppAPI`: URLSession with the app's User-Agent (the server marks the app by it).
struct URLSessionTransport: HttpTransport {
    let userAgent: String
    /// The `sesion` value of a signed-in person (sent as the cookie the server reads); nil for the entry calls.
    var session: String? = nil

    func send(_ request: HttpRequest) async throws -> HttpResponse {
        guard let url = URL(string: request.url) else { throw URLError(.badURL) }
        var r = URLRequest(url: url, timeoutInterval: 20)
        r.httpMethod = request.method
        r.setValue(userAgent, forHTTPHeaderField: "User-Agent")
        r.setValue("application/json", forHTTPHeaderField: "Accept")
        if let session { r.setValue("sesion=\(session)", forHTTPHeaderField: "Cookie") }
        for (k, v) in request.headers { r.setValue(v, forHTTPHeaderField: k) }
        if let body = request.body {
            r.httpBody = body
            r.setValue("application/json", forHTTPHeaderField: "Content-Type")
        }
        let (data, response) = try await URLSession.shared.data(for: r)
        return HttpResponse(status: (response as? HTTPURLResponse)?.statusCode ?? 0, body: data)
    }
}
