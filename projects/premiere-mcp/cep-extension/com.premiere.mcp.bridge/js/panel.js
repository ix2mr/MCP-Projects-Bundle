(function () {
    "use strict";

    var http = require("http");
    var csInterface = new CSInterface();
    var PORT = parseInt(process.env.PREMIERE_MCP_PORT || "8787", 10);
    var server = null;

    var statusEl = document.getElementById("status");
    var endpointEl = document.getElementById("endpoint");
    var logEl = document.getElementById("log");

    endpointEl.textContent = "http://127.0.0.1:" + PORT;

    function log(msg) {
        var ts = new Date().toLocaleTimeString();
        logEl.textContent = "[" + ts + "] " + msg + "\n" + logEl.textContent;
    }

    function setStatus(online, text) {
        statusEl.textContent = text;
        statusEl.className = "badge " + (online ? "online" : "offline");
    }

    function runExtendScript(fnName, payload, callback) {
        var jsonArg = JSON.stringify(payload || {});
        // Escape backslashes and single quotes for safe ExtendScript string literal
        var escaped = jsonArg.replace(/\\/g, "\\\\").replace(/'/g, "\\'").replace(/\r/g, "\\r").replace(/\n/g, "\\n");
        var script = "PremiereMCP.dispatch('" + fnName + "', '" + escaped + "')";
        csInterface.evalScript(script, function (rawResult) {
            if (!rawResult || rawResult === "EvalScript error.") {
                callback({ success: false, error: "ExtendScript execution failed: " + rawResult });
                return;
            }
            try {
                callback(JSON.parse(rawResult));
            } catch (e) {
                callback({ success: false, error: "Invalid JSON from ExtendScript", raw: rawResult });
            }
        });
    }

    function startServer() {
        if (server) {
            try { server.close(); } catch (e) {}
            server = null;
        }

        server = http.createServer(function (req, res) {
            res.setHeader("Content-Type", "application/json; charset=utf-8");

            if (req.method === "GET" && req.url === "/health") {
                res.writeHead(200);
                res.end(JSON.stringify({ ok: true, bridge: "com.premiere.mcp.bridge", port: PORT }));
                return;
            }

            if (req.method === "POST" && req.url === "/action") {
                var body = "";
                req.on("data", function (chunk) { body += chunk; });
                req.on("end", function () {
                    var parsed;
                    try {
                        parsed = JSON.parse(body || "{}");
                    } catch (e) {
                        res.writeHead(400);
                        res.end(JSON.stringify({ success: false, error: "Invalid JSON request body" }));
                        return;
                    }

                    var action = parsed.action || "";
                    var payload = parsed.payload || {};
                    log("-> " + action);

                    runExtendScript(action, payload, function (result) {
                        log("<- " + action + " (" + (result.success ? "OK" : "ERR") + ")");
                        res.writeHead(200);
                        res.end(JSON.stringify(result));
                    });
                });
                return;
            }

            res.writeHead(404);
            res.end(JSON.stringify({ success: false, error: "Not found" }));
        });

        server.on("error", function (err) {
            setStatus(false, "Error");
            log("Server error: " + err.message);
        });

        server.listen(PORT, "127.0.0.1", function () {
            setStatus(true, "Listening");
            log("Bridge listening on http://127.0.0.1:" + PORT);
        });
    }

    document.getElementById("btnRestart").addEventListener("click", startServer);
    document.getElementById("btnClear").addEventListener("click", function () {
        logEl.textContent = "";
    });

    startServer();
})();
