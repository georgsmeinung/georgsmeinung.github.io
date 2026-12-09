// Applies a saved theme before rendering to avoid flicker. Loaded synchronously in <head>.
// With no saved choice, the stylesheet follows the operating system's color scheme.
(function () {
    try {
        var t = localStorage.getItem('theme');
        if (t) document.documentElement.setAttribute('data-theme', t);
    } catch (e) { }
})();
