# Credits and licences

The plugin's code and instructions are MIT licensed (see `LICENSE`). It ships no third-party code, model, texture or
dataset. The `region` command reads public datasets at run time and writes their credits into each study's
`study.json` ▸ `credits`. Deliver those credits with every model, image, film or page made from a study.

## Datasets the `region` command reads

| Dataset | Used for | Licence and required notice |
|---|---|---|
| Copernicus DEM GLO-30, on AWS ([registry](https://registry.opendata.aws/copernicus-dem/)) | Terrain heights (a surface model: canopy and roofs included) | Copernicus WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. Free licence for Copernicus DEM; say the grid was modified. |
| ESA WorldCover 2021 v200 ([data access](https://esa-worldcover.org/en/data-access)) | Global land cover | CC BY 4.0. © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. |
| Meta and WRI High Resolution Canopy Height Maps v2 (CHMv2, [registry](https://registry.opendata.aws/dataforgood-fb-forestsv2/)) | Tree and shrub heights | CC BY 4.0. Meta and World Resources Institute (WRI). Source imagery for CHM © 2016 Vantor. Say it was clipped and reprojected. |
| MapBiomas Brazil, Collection 7.1, 2021 (optional `--brazil-2021`, [ImageServer](https://ic.imagery1.arcgis.com/arcgis/rest/services/MapBiomas/ImageServer), [project](https://brasil.mapbiomas.org/)) | Coffee, sugarcane, planted forest and other uses in Brazil | CC BY 4.0. MapBiomas Project – Collection 7.1 of the Annual Series of Land Cover and Land Use Maps of Brazil. |
| Sentinel-2 L2A Collection 1, through Element 84 Earth Search ([STAC](https://earth-search.aws.element84.com/v1)) | Dated optical colour and clear-sky check | Contains modified Copernicus Sentinel data (year). The study names the scene and acquisition time. |
| Imagery you supply (`--imagery`), for example INPE CBERS-4A WPM 2 m ([collection](https://data.inpe.br/bdc/stac/v1/collections/CB4A-WPM-PCA-FUSED-1)) | Finer optical colour and row direction | The credit you pass in `--imagery-credit` (INPE CBERS-4A data is CC BY 4.0). |
| A regional inventory you supply (`--land-use`) | Local crop or forest classes | The credit you pass in `--land-use-credit`. |

Google Maps, Google Earth and Earth Studio are used only to look at the place. Follow Google's geo guidelines before
reusing their output: https://about.google/brand-resource-center/products-and-services/geo-guidelines/

## Bicycle simulation

`bicycle/` is original code. Its parameters and equations come from published work, cited in `bicycle/DYNAMICS.md`:
the front-steered pendulum comparison (PLOS ONE), the Meijaard et al. bicycle benchmark, Kooijman and Schwab's rider
control review, Martin et al.'s cycling power validation and bicycle tyre force measurements (Politecnico di Milano).
`cyclist.js` draws with the host page's own Three.js (MIT, https://threejs.org/), which the plugin does not include.
