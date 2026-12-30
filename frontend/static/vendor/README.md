# Vendored front-end libraries

Copied unmodified from the npm packages (downloaded with `npm pack`, which checks the
registry's sha512 integrity), so the pages work without a CDN. Each folder keeps its licence.

| Library | Version | Licence | Files | npm integrity |
|---|---|---|---|---|
| Leaflet | 1.9.4 | BSD-2-Clause | `leaflet/leaflet.js`, `leaflet.css`, `images/` | `sha512-nxS1ynzJOmOlHp+iL3FyWqK89GtNL8U8rvlMOsQdTTssxZwCXh8N2NB3GDQOL+YR3XnWyZAxwQixURb+FA74PA==` |
| Chart.js | 4.6.4 | MIT | `chartjs/chart.umd.min.js` | `sha512-gY/VvLgTTN1lLn3CPDjkaNp3SGj8rYbE0mQy3DAGJO4Gi8wyRz3045j8srUntjZpJCwErHBJ/bww1X9OGnZdAQ==` |
| protomaps-leaflet | 5.1.0 | BSD-3-Clause | `protomaps-leaflet/protomaps-leaflet.js` (draws the offline farm map; no network request of its own) | `sha512-N0YY1Gbw5nZ9n8VUOvwHKm/w3zhTTuaZEeMZl8doHemeM4ujGPp2otI6t4Sgqrz8iM4svx2rpG1Q17rHkOWSaA==` |
| model-viewer | 4.4.0 | Apache-2.0 | `model-viewer/model-viewer.min.js` (three.js bundled) | `sha512-8z1SB5sPlzKoak5mdx/D31brBakPYm3Qi31EfAucHAUrtrHHCbabypkKvSwReYhUpPaxyJ46oT47uWE/hrs1Zw==` |

Update (PowerShell, in an empty folder):
```powershell
npm pack leaflet@<v> chart.js@<v> protomaps-leaflet@<v> @google/model-viewer@<v>
```
then extract and copy the same files, and update this table.

Map background: see `static/js/basemap.js` and the frontend README ("Map tiles"): the farm map
saved on the server (works without internet) under Esri satellite / street tiles (internet).
