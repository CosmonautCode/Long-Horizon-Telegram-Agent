// Runs before the den's module script. If anything fails, or the den has not drawn after a few
// seconds, it says so on screen and reports it to the bot's log, then tells Telegram the page is
// ready so its loading screen goes away. A plain (non-module) script, so it runs on old webviews.
(function () {
  var sent = 0;

  function report(kind, message) {
    if (sent >= 5) return;
    sent += 1;
    var tg = window.Telegram && window.Telegram.WebApp;
    var body = JSON.stringify({
      kind: kind,
      message: String(message || "").slice(0, 500),
      platform: tg ? tg.platform + " " + tg.version : "no Telegram",
      has_init_data: Boolean(tg && tg.initData),
      agent: navigator.userAgent.slice(0, 200),
    });
    try {
      fetch("/api/den/client-log", { method: "POST", headers: { "Content-Type": "application/json" }, body: body });
    } catch (e) { /* nothing more to do */ }
  }

  function say(text) {
    var root = document.getElementById("den");
    if (!root) return;
    var p = document.createElement("p");
    p.className = "den-wait";
    p.textContent = text;
    root.replaceChildren ? root.replaceChildren(p) : (root.innerHTML = "", root.appendChild(p));
  }

  window.addEventListener("error", function (event) {
    var where = event.filename ? " (" + event.filename.split("/").pop() + ":" + event.lineno + ")" : "";
    report("error", (event.message || "script error") + where);
    say("The den hit a snag: " + (event.message || "a script failed") + ". It has been reported.");
  }, true);
  window.addEventListener("unhandledrejection", function (event) {
    report("rejection", event.reason && event.reason.message ? event.reason.message : event.reason);
  });

  window.denBoot = { report: report };
  report("opened", location.pathname + location.search);

  setTimeout(function () {
    if (document.querySelector("#den .den-wait")) {
      report("stuck", "still on the loading text after 6 s");
      say("The den is taking a while. Close it and open it again.");
    }
    try { window.Telegram.WebApp.ready(); } catch (e) { /* not in Telegram */ }
  }, 6000);
})();
