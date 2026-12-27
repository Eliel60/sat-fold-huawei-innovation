# Vendored front-end libraries

Copied unmodified from the npm packages (downloaded with `npm pack`, which checks the
registry's sha512 integrity), so the pages work without a CDN. Each folder keeps its licence.

| Library | Version | Licence | Files | npm integrity |
|---|---|---|---|---|
| Leaflet | 1.9.4 | BSD-2-Clause | `leaflet/leaflet.js`, `leaflet.css`, `images/` | `sha512-nxS1ynzJOmOlHp+iL3FyWqK89GtNL8U8rvlMOsQdTTssxZwCXh8N2NB3GDQOL+YR3XnWyZAxwQixURb+FA74PA==` |
| Chart.js | 4.6.4 | MIT | `chartjs/chart.umd.min.js` | `sha512-gY/VvLgTTN1lLn3CPDjkaNp3SGj8rYbE0mQy3DAGJO4Gi8wyRz3045j8srUntjZpJCwErHBJ/bww1X9OGnZdAQ==` |
| model-viewer | 4.4.0 | Apache-2.0 | `model-viewer/model-viewer.min.js` (three.js bundled) | `sha512-8z1SB5sPlzKoak5mdx/D31brBakPYm3Qi31EfAucHAUrtrHHCbabypkKvSwReYhUpPaxyJ46oT47uWE/hrs1Zw==` |

Update (PowerShell, in an empty folder):
```powershell
npm pack leaflet@<v> chart.js@<v> @google/model-viewer@<v>
```
then extract and copy the same files, and update this table.

Map tiles come from CARTO Dark Matter (OpenStreetMap data; © OpenStreetMap contributors, © CARTO;
internet needed). Without internet the map shows the animal markers on a blank background.
