"use strict";

// Kennzeichnet den aktuellen Navigationspunkt. Kein Build-Werkzeug, keine
// externen Abhängigkeiten; die Seite funktioniert auch ohne dieses Skript.
document.addEventListener("DOMContentLoaded", function () {
  var pfad = window.location.pathname;
  var links = document.querySelectorAll(".nav a");
  for (var i = 0; i < links.length; i += 1) {
    var ziel = links[i].pathname;
    var passt =
      ziel === "/"
        ? pfad === "/"
        : pfad === ziel || pfad.indexOf(ziel + "/") === 0;
    if (passt) {
      links[i].classList.add("aktiv");
      links[i].setAttribute("aria-current", "page");
    }
  }
});
