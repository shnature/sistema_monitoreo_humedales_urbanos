# Pipeline de Riesgo de Contaminación

Genera el raster de riesgo multicriterio y las estadísticas zonales por humedal que consume el visor (`index.html`).

## Requisitos

- Python 3.10+
- Dependencias: `rasterio`, `geopandas`, `shapely`, `numpy`, `Pillow`

```bash
pip install -r requirements.txt
```

> **Nota Windows**: las wheels precompiladas de `rasterio` y `pyproj` ya incluyen GDAL embebido. No se necesita instalar GDAL del sistema. Si tienes QGIS instalado, su GDAL no es accesible desde Python del sistema; este pipeline usa su propio GDAL vía pip.

## Entradas

| Archivo | Tamaño | Contenido |
|---------|--------|-----------|
| `data/humedales-urbanos.geojson` | 3,7 MB | 107 polígonos (WGS84) |
| `data/subsubcuencas-chile.geojson` | 19 MB | 1.672 MultiPolygon (WGS84, clave `ID_IDE`) |
| `data/sinader-2024-annual.geojson` | 6 MB | 9.096 instalaciones puntuales con `cantidad_toneladas` anual |

> `sinader-2024-annual.geojson` se genera con `npm run aggregate-annual` desde la raíz del proyecto.

## Salidas

| Archivo | Contenido |
|---------|-----------|
| `output/risk_raster.tif` | GeoTIFF float32 (EPSG:3857), banda única con valor continuo 0-100. Debuggable en QGIS. |
| `output/risk_raster.png` | PNG RGBA georreferenciado (paleta de 5 categorías, transparente fuera del análisis). Cargado por MapLibre como `image` source. |
| `data/risk_stats.json` | Zonal stats por humedal + metadata del raster (bounds, coordenadas para image source). |
| `cache/analysis_units.gpkg` | Unidades de análisis (unión de subsubcuencas por humedal). Debuggable en QGIS. |
| `cache/humedal_subsubcuencas.json` | Mapeo humedal → subsubcuencas intersectadas (IDs + nombres). |

## Uso

```bash
# Desde la raíz del proyecto
py risk_pipeline/generate_risk.py

# Ignorando cache (recalcula analysis_units)
py risk_pipeline/generate_risk.py --no-cache
```

Tiempo de ejecución típico: ~20 segundos (incluye reproyección, rasterización, álgebra de mapas, zonal stats y export).

## Metodología

### 1. Unidades de análisis

Para cada humedal, se identifican las subsubcuencas que lo intersectan (`geopandas.sjoin` con `predicate='intersects'`). La unidad de análisis de cada humedal es la unión espacial (`shapely.ops.unary_union`) de esas subsubcuencas. Las instalaciones SINADER consideradas son únicamente las que caen dentro de esa unidad (`predicate='within'`).

### 2. Rasterización

Se reproyecta todo a EPSG:3857 (Web Mercator) para cálculo de distancias en metros. Se crea un grid a `RESOLUCION_M` (200 m) por píxel que cubre la bbox de todas las unidades de análisis. Se rasteriza el ID de unidad por píxel (`rasterio.features.rasterize`).

### 3. Álgebra de mapas

Para cada píxel dentro del área de análisis, se suman los aportes de las instalaciones de su unidad:

```
aporte_k = exp(-d_k / τ) × log1p(tons_k) / log1p(max_tons) × factor_rubro_k
riesgo_pixel = 100 × (1 - exp(-Σ aportes / SCALE))
```

`SCALE` se calibra automáticamente para que el percentil 95 de los píxeles con aportes > 0 caiga en ~85 (saturación suave en 100 para outliers).

### 4. Exportación

- **GeoTIFF**: banda float32 con valor continuo 0-100, NaN fuera del análisis.
- **PNG RGBA**: reproyectado a WGS84, paleta de 5 categorías con opacidad graduada (60-230), transparente fuera del análisis. MapLibre lo carga como `image` source con las 4 coordenadas de la bbox.
- **risk_stats.json**: para cada humedal, `risk_score` (p95 del raster dentro del polígono), `risk_mean`, `risk_max`, categoría, n_instalaciones, emisiones_totales, distancias min/prom/max al centroide, subsubcuencas usadas, distribución por rubro.

## Configuración

Todos los parámetros están en `config.py`:

| Parámetro | Default | Descripción |
|-----------|---------|-------------|
| `RESOLUCION_M` | 200 | Resolución del raster (m/px) |
| `TAU_DECIMIENTO_M` | 1000 | Tau del decaimiento exponencial |
| `PESOS` | 50/30/20 | Emisiones / actividad / distancia |
| `RUBRO_FACTOR` | 1.0 a 0.1 | Factor por rubro (19 categorías) |
| `MAX_PIXELS_PER_AXIS` | 30000 | Cota para evitar rasters gigantes |

Modificar y re-ejecutar regenera todas las salidas.

## Validación

El pipeline imprime al finalizar:
- Histograma del raster por categoría (conteo de píxeles).
- Estadísticas: min, max, mean, p95 del raster.
- Calibración de `SCALE` (p95 y SCALE resultante).
- Validación de que los 19 rubros del SINADER están en `RUBRO_FACTOR`.

## Limitaciones conocidas

- **Cap a 80 instalaciones por píxel**: para unidades con muchas instalaciones (ej. 2.468 en una unidad metropolitana), se capan a las 80 más cercanas al centroide. Con decaimiento exponencial, las lejanas aportan <0.1%.
- **Distancias en Web Mercator**: introduce ~0.3% de error a latitudes de Chile. Aceptable para este análisis; para mayor precisión usar UTM por zona.
- **Memoria**: el grid de Chile continental a 200 m es ~64M píxeles. Requiere ~1 GB RAM durante el cómputo.
