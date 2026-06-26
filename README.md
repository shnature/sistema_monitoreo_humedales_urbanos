# Sistema de Monitoreo de Humedales Urbanos

[![Estado](https://img.shields.io/badge/estado-activo-10b981)]()
[![Stack](https://img.shields.io/badge/stack-vanilla_JS_%2B_MapLibre_GL-06b6d4)]()
[![Datos](https://img.shields.io/badge/datos-Emisiones_%2B_Humedales_%2B_Subsubcuencas-f59e0b)]()
[![Pipeline](https://img.shields.io/badge/pipeline-Python_%2B_Node-ef4444)]()

Sistema de monitoreo territorial para la visualización, filtrado y análisis geoespacial de humedales urbanos y fuentes de emisiones de residuos en Chile. Construido con principios **KISS**: una sola página HTML, sin frameworks ni dependencias complejas de build.

El **modelo de riesgo de contaminación** se precomputa con un pipeline Python (raster multicriterio a 200 m/px) que el visor consume como capa raster + JSON de estadísticas zonales.

---

## Capas disponibles

| Capa | Origen | Features | Renderizado |
|------|--------|----------|-------------|
| **Humedales Urbanos** | Ministerio del Medio Ambiente | 107 polígonos | Relleno blanco/gris + borde |
| **Emisiones de residuos 2024** | CKAN / RETC (SINADER) | 9.096 instalaciones | Puntos coloreados por toneladas/rubro/tratamiento |
| **Subsubcuencas hidrográficas** | DGA / IDE Chile | 1.672 polígonos | Bordes suaves cyan (sin relleno) |
| **Superficie de Riesgo (raster)** | Precomputado por pipeline Python | Raster 200 m/px RGBA | Mapa de calor rojo graduado (image source) |

---

## Modelo de Riesgo de Contaminación

### Metodología (multicriterio espacial continuo)

El modelo abandona el enfoque anterior de buffers fijos y conteo simple. Ahora sigue un análisis multicriterio basado en procesamiento raster:

1. **Unidad de análisis**: para cada humedal, se identifican las subsubcuencas hidrográficas que lo intersectan. La unidad de análisis es la unión espacial de esas subsubcuencas (no un buffer de 2 km).
2. **Instalaciones consideradas**: únicamente las instalaciones SINADER ubicadas dentro de la unidad de análisis del humedal.
3. **Superficie de riesgo continua**: para cada píxel del área de análisis, se calcula un índice 0-100 combinando:
   - **Decaimiento exponencial por distancia**: `w(d) = exp(-d/τ)` con `τ = 1000 m`. Una instalación a 100 m aporta ~90%, a 1 km ~37%, a 5 km ~0.7%.
   - **Emisiones normalizadas (log)**: `log1p(toneladas) / log1p(max_toneladas)` — robusta a outliers.
   - **Factor de actividad económica**: 19 rubros clasificados en 5 niveles (1.0 a 0.1).
4. **Ponderación**: emisiones 50 %, actividad 30 %, distancia 20 %.
5. **Saturación suave**: `riesgo = 100 * (1 - exp(-Σ aportes / SCALE))` donde `SCALE` se calibra automáticamente para que el percentil 95 caiga en ~85.
6. **Estadísticas zonales**: para cada humedal, se extrae el percentil 95 del raster dentro de su polígono como score final.

### Clasificación visual

| Categoría | Rango | Color |
|-----------|-------|-------|
| Muy Bajo | 0–20 | `#fee2e2` |
| Bajo | 20–40 | `#fca5a5` |
| Moderado | 40–60 | `#f87171` |
| Alto | 60–80 | `#ef4444` |
| Muy Alto | 80–100 | `#b91c1c` |

### Factores por rubro

| Factor | Rubros |
|--------|--------|
| 1.0 (Alto) | Industria química/plástico/caucho, Refinería, Gestores de residuos, Termoeléctricas, Papel/celulosa, Minería |
| 0.8 (Medio-Alto) | Agropecuaria, Pesca/acuicultura, Plantas tratamiento aguas servidas, Cemento/cal/yeso, Madera/silvicultura |
| 0.6 (Medio) | Otras manufactureras, Construcción, Captación/agua, Otras centrales eléctricas |
| 0.3 (Bajo) | Comercio mayorista, Comercio minorista, Vehículos automotores |
| 0.1 (Muy Bajo) | Otras actividades |

---

## Funcionalidades Principales

### Panel de Control Superior
- **Inicialización Automática**: El visor cartográfico MapLibre se inicializa de forma completamente automática al cargar el sitio.
- **Restaurar vista**: Permite restablecer el enfoque de cámara a la extensión territorial nacional de todos los humedales del país.
- **Filtros inteligentes y adaptados**: Chips de filtros (región, comuna, área, nombre, proceso) en la barra superior que se adaptan dinámicamente. Muestran selectores dropdown para campos categóricos (evitando errores tipográficos) y controles de operador con campo numérico para el área, implementando normalización unicode de caracteres e insensibilidad a tildes/mayúsculas.
- **Selector de mapa base**: Tres opciones (Oscuro / Satélite / Claro) con cambio inmediato. Incorpora ajuste de contraste y grosor automático para el contorno de humedales sobre el mapa base claro.
- **Estado del visor**: Monitor dinámico de conexión e inicialización.

### Panel de Leyendas (Lateral Izquierdo)
- **Leyendas Colapsables**: Cabeceras interactivas colapsables de forma individual para optimizar el espacio vertical.
- **Humedales Urbanos**: Leyenda con coloración por nivel de riesgo (5 categorías).
- **Emisiones**: Leyenda dinámica con selector (toneladas / rubro / tratamiento).
- **Riesgo**: Leyenda de 5 niveles en rojos graduados.
- **Control de capas**: Toggles para humedales, emisiones, subsubcuencas y superficie de riesgo (raster).

### Panel Derecho (3 pestañas)

#### Tab Humedales
- 3 gráficos Chart.js: distribución por región, proceso urbano y área.

#### Tab Emisiones
- 4 gráficos Chart.js: rubros, tratamientos, toneladas por región y por rubro.
- **Clusters con suma de toneladas**: las burbujas de agrupamiento muestran el total acumulado de emisiones (formateado: `1.2M t`, `45k t`, `120 t`) en vez del conteo de puntos.

#### Tab Riesgo
- **Panel de detalle** (al hacer clic en un humedal del mapa):
  - Scorecard con riesgo 0-100 y categoría (clic para desplegar desglose explicativo).
  - **Desglose del cálculo multicriterio**: al hacer clic en la scorecard, se muestran los factores (emisiones, actividad, distancia), sus valores, pesos, contribuciones relativas y el aporte total pre-SCALE.
  - Métricas: instalaciones, emisiones totales, distancias mín/prom/máx, subsubcuencas.
  - Chips de subsubcuencas usadas en el análisis (con nombres reales).
  - Gráfico de distribución de instalaciones por rubro.
  - **Pulsos de flujo animados**: desde cada instalación hacia el punto más cercano del contorno del humedal.
- **Estadísticas globales**: humedales analizados, riesgo promedio, máximo, humedal más crítico, instalaciones totales.
- **Botón Centrar en Humedal Crítico**: enfoca el mapa sobre el humedal con mayor riesgo.
- **Exportación**: GeoJSON y Shapefile (ZIP) con todas las propiedades enriquecidas.
- **Histograma global** de distribución por categoría.

### Interacciones de mapa
- **Hover en humedal**: popup con nombre, región, comuna, área, proceso.
- **Click en humedal**: selecciona el humedal, resalta sus subsubcuencas, abre el panel de detalle, muestra pulsos de flujo.
- **Hover en punto SINADER**: popup con establecimiento, rubro, **toneladas emitidas (t/año)**, tratamiento.
- **Click en cluster SINADER**: expande el zoom.

### Exportación
- **GeoJSON**: descarga los 107 humedales con todas las propiedades originales + stats de riesgo.
- **Shapefile (ZIP)**: mismo contenido con sanitización DBF (claves ≤10 chars, valores ≤254 chars).

---

## Tecnologías

| Librería | Uso |
|----------|-----|
| [MapLibre GL JS 4.3](https://maplibre.org/) | Motor de renderizado cartográfico |
| [Turf.js 6](https://turfjs.org/) | Cálculos geoespaciales (bbox, featureCollection) |
| [Chart.js 4.4](https://www.chartjs.org/) | Gráficos y histogramas |
| [Tailwind CSS](https://tailwindcss.com/) | Estilo visual vía CDN |
| [shp-write](https://github.com/mapbox/shp-write) | Generador de Shapefile (ZIP) en cliente |

### Pipeline (precomputación)

| Herramienta | Uso |
|-------------|-----|
| [Node.js](https://nodejs.org/) + `exceljs` | Conversión Excel → GeoJSON |
| [Node.js](https://nodejs.org/) | Agregación anual de SINADER por instalación |
| [Python 3.10+](https://python.org/) + `rasterio`, `geopandas`, `numpy`, `Pillow` | Raster multicriterio + zonal stats |

---

## Cómo usar

### 1. Precomputar los datos del modelo de riesgo

```bash
# (a) Agregar SINADER mensual → anual (requiere data/sinader-2024.geojson, 395 MB)
npm run aggregate-annual
# Produce: data/sinader-2024-annual.geojson (~6 MB)

# (b) Generar raster de riesgo + zonal stats (requiere Python + dependencias)
pip install -r risk_pipeline/requirements.txt
py risk_pipeline/generate_risk.py
# Produce: risk_pipeline/output/risk_raster.png, data/risk_stats.json
```

### 2. Servir el visor localmente

```bash
# Con Python
py -m http.server 8000

# O con Node.js
npx http-server -p 8000 -c-1
```

### 3. Abrir `http://localhost:8000` en el navegador y hacer clic en **Inicializar mapa**.

---

## Estructura de Archivos

```
GEOAI/
  index.html                              ← Aplicación (HTML+CSS+JS en un archivo)
  package.json                            ← Config Node + scripts npm

  data/                                   ← Datos geoespaciales
    humedales-urbanos.geojson             ← Capa de humedales (107 polígonos)
    subsubcuencas-chile.geojson           ← Capa de subsubcuencas (1.672 polígonos)
    sinader-2024.geojson                  ← SINADER crudo (395 MB, mensual, gitignored)
    sinader-2024-annual.geojson           ← SINADER agregado anual (9.096, gitignored)
    risk_stats.json                       ← Zonal stats por humedal (gitignored)

  scripts/                                ← Scripts de procesamiento de datos
    aggregate-sinader-annual.js           ← Agregación anual SINADER
    convert-excel-to-geojson.js           ← Excel → GeoJSON crudo
    optimize-geojson.js                   ← Optimización GeoJSON (legacy)

  risk_pipeline/                          ← Pipeline Python de riesgo
    config.py                             ← Parámetros del modelo (pesos, τ, factores)
    generate_risk.py                      ← Pipeline principal (raster + zonal stats)
    requirements.txt                      ← Dependencias Python
    cache/                                ← Caches generables (gitignored)
    output/                               ← Salidas raster (gitignored)
      risk_raster.tif                     ← GeoTIFF float32 (debuggable en QGIS)
      risk_raster.png                     ← PNG RGBA para MapLibre image source

  docs/                                   ← Documentación
    actualizacion-modelo-riesgo.md        ← Spec del modelo de riesgo
    contrato.md                           ← Spec original de la UI
```

---

## Configuración del modelo

Todos los parámetros del modelo de riesgo están en `risk_pipeline/config.py`:

- `RESOLUCION_M`: resolución del raster en metros por píxel (default: 200).
- `TAU_DECIMIENTO_M`: tau del decaimiento exponencial en metros (default: 1000).
- `PESOS`: ponderación de emisiones/actividad/distancia (default: 50/30/20).
- `RUBRO_FACTOR`: factor 0-1 por rubro de actividad económica.

Modificar estos valores y re-ejecutar `py risk_pipeline/generate_risk.py` regenera el raster y las stats.

---

## Licencia

MIT — [Ministerio del Medio Ambiente](https://mma.gob.cl) datos abiertos
