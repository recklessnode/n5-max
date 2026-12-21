/* Counts visits on our own server: page, referring site and, from the request itself, time, IP address and browser.
 * No cookies. Runs only on the public address; a failure never affects the page. */
(function () {
  if (location.hostname !== "recklessnode.github.io") return;
  function send(event) {
    try {
      navigator.sendBeacon("https://stats.reckless.systems/hit", JSON.stringify({
        event: event,
        page: location.pathname.replace(/index\.html$/, ""),
        referrer: document.referrer
      }));
    } catch (_) {}
  }
  send("view");
  function click(e) {
    var a = (e.button === 0 || e.button === 1) && e.target.closest && e.target.closest("a[href]");
    if (!a) return;
    if (/\.pdf$/.test(a.pathname)) send("pdf");
    else if (a.hostname === "www.minisforum.com") send("product");
  }
  document.addEventListener("click", click);
  document.addEventListener("auxclick", click);
})();
