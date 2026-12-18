/**
 * Minimal self-contained CEP CSInterface wrapper for Adobe Premiere Pro.
 */
function CSInterface() {}

CSInterface.prototype.evalScript = function (script, callback) {
    if (window.__adobe_cep__) {
        window.__adobe_cep__.evalScript(script, callback || function () {});
    } else if (callback) {
        callback("EvalScript error: __adobe_cep__ not available");
    }
};
