// The page is dark until its reader chooses otherwise: see src/lib/ground.ts,
// which says it again once it is there. Apart, so that a light page is not
// dark first for as long as the rest takes to come.
(function () {
  var ground = null;
  try {
    // What this browser kept while Meepearl still bore the name of Mariner:
    // moved here, before anything reads it.
    Object.keys(localStorage).forEach(function (kept) {
      if (!/^mariner[-.]/.test(kept)) return;
      var ours = "meepearl" + kept.slice("mariner".length);
      if (localStorage.getItem(ours) === null) {
        localStorage.setItem(ours, localStorage.getItem(kept));
      }
      localStorage.removeItem(kept);
    });
    ground = localStorage.getItem("meepearl-ground");
  } catch (error) {
    // A browser that keeps nothing.
  }
  var light =
    ground === "light" ||
    (ground === "device" &&
      window.matchMedia("(prefers-color-scheme: light)").matches);
  document.documentElement.classList.toggle("dark", !light);
})();
