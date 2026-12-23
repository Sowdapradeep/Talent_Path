// Light is the default; apply a saved dark choice before first paint (no light flash in dark mode).
// A file rather than an inline script, so the Content-Security-Policy needs no 'unsafe-inline' for scripts.
if (localStorage.getItem("talentpath.theme") === "dark") document.documentElement.classList.add("dark");
