// Background of every map (/map/ and /outbreak/).
//
// The collars talk LoRa to the farm server, so there may be no internet on the farm. The map of
// the farm area (OpenStreetMap data, file data/maps/farm.pmtiles made by
// `manage.py download_offline_map`) is served by the farm server itself and always drawn at the
// bottom. When there is internet, Esri's satellite photo (or street map) is drawn over it; when
// there is not, those tiles fail and the farm map shows through, with a note in the corner.
//
// No API key: CARTO basemaps answer "API KEY REQUIRED" and tile.openstreetmap.org answers
// "Access blocked", so neither is used. Esri tiles: check Esri's terms before commercial use.
(function () {
  "use strict";
  const ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/";
  const tiles = (service, extra) => L.tileLayer(ESRI + service + "/MapServer/tile/{z}/{y}/{x}",
    Object.assign({ maxZoom: 19, maxNativeZoom: 18, zIndex: 2,
      referrerPolicy: "strict-origin-when-cross-origin" }, extra));

  function note(map) {
    const box = L.control({ position: "bottomleft" });
    box.onAdd = () => {
      const div = L.DomUtil.create("div", "map-note");
      div.hidden = true;
      return div;
    };
    box.addTo(map);
    return box.getContainer();
  }

  window.lmBasemap = function (map, offlineUrl) {
    const noteEl = note(map);
    let offline = null;
    if (offlineUrl && window.protomapsL) {
      offline = protomapsL.leafletLayer({ url: offlineUrl, flavor: "dark", lang: "en", zIndex: 1,
        maxZoom: 19, attribution: 'Farm map (offline): <a href="https://protomaps.com">Protomaps</a> &copy; ' +
          '<a href="https://openstreetmap.org/copyright">OpenStreetMap</a> contributors' });
      offline.addTo(map);                      // always under the online layers
    }
    const satellite = L.layerGroup([
      tiles("World_Imagery", {
        attribution: "Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community",
      }),
      tiles("Reference/World_Boundaries_and_Places", { zIndex: 3, opacity: 0.9 }),
    ]);
    const streets = tiles("World_Street_Map", {
      attribution: "Tiles &copy; Esri &mdash; Source: Esri, HERE, Garmin, USGS, OpenStreetMap contributors and the GIS user community",
    });
    const layers = { "Satellite (internet)": satellite, "Map (internet)": streets };
    if (offline) layers["Farm map only (no internet)"] = L.layerGroup();
    satellite.addTo(map);
    L.control.layers(layers, null, { position: "topright" }).addTo(map);

    // No internet: say which map is shown
    let failed = 0;
    const onError = () => {
      failed += 1;
      if (failed < 3) return;
      noteEl.textContent = offline
        ? "No internet: showing the farm map saved on this server."
        : "No internet and no offline map yet (run manage.py download_offline_map).";
      noteEl.hidden = false;
    };
    const onLoad = () => { failed = 0; noteEl.hidden = true; };
    [satellite.getLayers()[0], streets].forEach((l) => l.on("tileerror", onError).on("tileload", onLoad));
    return { satellite, streets, offline };
  };
})();
