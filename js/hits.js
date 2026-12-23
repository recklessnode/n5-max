/* Counts visits on our own server: page, referring site and, from the request itself, time, IP address and browser.
 * A ?from=name tag on a link we shared is recorded, then removed from the address bar so it is not passed on.
 * No cookies. Runs only on the public address; a failure never affects the page. */
(function () {
  if (location.hostname !== "recklessnode.github.io") return;
  var query = new URLSearchParams(location.search);
  var source = query.get("from") || "";
  function send(event) {
    try {
      navigator.sendBeacon("https://stats.reckless.systems/hit", JSON.stringify({
        event: event,
        page: location.pathname.replace(/index\.html$/, ""),
        referrer: document.referrer.slice(0, 500),
        source: source.toLowerCase().slice(0, 30)
      }));
    } catch (_) {}
  }
  send("view");
  if (source) {
    query.delete("from");
    var rest = query.toString();
    try { history.replaceState(history.state, "", location.pathname + (rest ? "?" + rest : "") + location.hash); } catch (_) {}
  }
  function click(e) {
    var a = (e.button === 0 || e.button === 1) && e.target.closest && e.target.closest("a[href]");
    if (!a) return;
    if (/\.pdf$/.test(a.pathname)) send("pdf");
    else if (a.hostname === "www.minisforum.com") send("product");
  }
  document.addEventListener("click", click);
  document.addEventListener("auxclick", click);
})();
