// Background of every map: real map tiles that need no API key.
// CARTO basemaps now answer "API KEY REQUIRED" and the volunteer-run tile.openstreetmap.org
// servers answer "Access blocked" to this app, so both were replaced (2026-12-30) by Esri's
// public ArcGIS Online tiles: satellite photo (default, with place names) or street map.
// Attribution is required and shown in the corner. Check Esri's terms before commercial use.
(function () {
  "use strict";
  const ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/";
  const tiles = (service, extra) => L.tileLayer(ESRI + service + "/MapServer/tile/{z}/{y}/{x}",
    Object.assign({ maxZoom: 19, maxNativeZoom: 18, referrerPolicy: "strict-origin-when-cross-origin" }, extra));

  window.lmBasemap = function (map) {
    const satellite = L.layerGroup([
      tiles("World_Imagery", {
        attribution: "Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community",
      }),
      tiles("Reference/World_Boundaries_and_Places", { pane: "overlayPane", opacity: 0.9 }),
    ]);
    const streets = tiles("World_Street_Map", {
      attribution: "Tiles &copy; Esri &mdash; Source: Esri, HERE, Garmin, USGS, OpenStreetMap contributors and the GIS user community",
    });
    satellite.addTo(map);
    L.control.layers({ "Satellite": satellite, "Map": streets }, null, { position: "topright" }).addTo(map);
    return { satellite, streets };
  };
})();
