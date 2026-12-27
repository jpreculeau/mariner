// The page is dark until its reader chooses otherwise: see src/lib/ground.ts,
// which says it again once it is there. Apart, so that a light page is not
// dark first for as long as the rest takes to come.
(function () {
  var ground = null;
  try {
    ground = localStorage.getItem("mariner-ground");
  } catch (error) {
    // A browser that keeps nothing.
  }
  var light =
    ground === "light" ||
    (ground === "device" &&
      window.matchMedia("(prefers-color-scheme: light)").matches);
  document.documentElement.classList.toggle("dark", !light);
})();
