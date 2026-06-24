# Log de Desarrollo

Reconstrucción cronológica del desarrollo del proyecto **Sistema de Monitoreo de Humedales Urbanos** (GEOAI), basada en el historial de commits y las funcionalidades implementadas.

---

## Etapa 1 — Visor territorial base

**Commit:** `ff910d9` · **Fecha:** 2026-06-21

### Objetivo
Construir el cascarón arquitectónico de un visor territorial interactivo para analizar humedales urbanos y emisiones de residuos en Chile.

### Cambios implementados
- Creación de `index.html` (aplicación monolítica: HTML+CSS+JS en un solo archivo, principio KISS).
- Carga de capa **Humedales Urbanos** (107 polígonos GeoJSON) con hover popup.
- Carga de capa **Emisiones SINADER** (puntos con clustering MapLibre).
- Implementación de filtros acumulativos (región, comuna, área, nombre, proceso) via feature-state.
- Análisis de riesgo v1: buffer fijo de 2 km + conteo de instalaciones SINADER.
- Panel derecho con 3 tabs (Humedales, Emisiones, Riesgo) y gráficos Chart.js.
- Exportación GeoJSON y Shapefile con sanitización DBF.
- Estética cyberpunk/synthwave con Tailwind CSS via CDN.

### Archivos creados
- `index.html`
- `Humedales Urbanos.geojson`
- `SubSubCuencas_Chile.geojson`
- `sinader-2024.geojson` (crudo, 395 MB)
- `convert-excel-to-geojson.js`
- `optimize-geojson.js`
- `Actualizacion_Modelo_Riesgo.md`
- `contrato.md`

### Problemas detectados
- Modelo de riesgo trivial (count × 5, satura a 20 instalaciones).
- Aplanado MultiPolygon infla estadísticas.
- `buffer_source_id` con índice filtrado rompe "Centrar en Humedal Crítico".
- Lógica de filtros duplicada entre `applyFiltersAndZoom` y `executeRiskAnalysis`.
- Código muerto: `window._cachedBuffer`, `sinaderLoaded`, `categoryLabels`.

---

## Etapa 2 — Refactor de layout y leyendas

**Commit:** `1b3f05c` · **Fecha:** 2026-06-22

### Objetivo
Mejorar la disposición visual de la interfaz y corregir la exportación Shapefile.

### Cambios implementados
- Reorganización del layout: barra superior con botones de acción y chips de filtro.
- Leyendas unificadas en panel lateral izquierdo.
- Preprocesador DBF personalizado: truncado de claves a 10 chars, resolución de colisiones, sanitización de valores.
- Actualización de lógica de zoom/centrado de cámara.

### Archivos modificados
- `index.html` (layout, CSS, JS de export)

---

## Etapa 3 — Mejoras de emisiones y clusters

**Commit:** `99621c3` · **Fecha:** 2026-06-23

### Objetivo
Mejorar la visualización de emisiones de residuos y el formato del popup.

### Cambios implementados
- Suma de emisiones en clusters (agregación de toneladas).
- Mejora del formato del hover popup de puntos SINADER.

### Archivos modificados
- `index.html`

---

## Etapa 4 — Modelo de riesgo multicriterio raster

**Commit:** `8e1680f` · **Fecha:** 2026-06-23

### Objetivo
Reemplazar el modelo de buffer 2 km + conteo por un modelo raster multicriterio continuo, según spec de `Actualizacion_Modelo_Riesgo.md`.

### Cambios implementados

#### Fase 0 — Refactor preparatorio
- Extracción de helpers compartidos: `getFilteredHumedales()`, `ensureSinaderLoaded()`.
- Creación de objeto `RISK_CONFIG` centralizado.
- Eliminación de código muerto.

#### Fase 1 — Agregación anual SINADER
- Script `aggregate-sinader-annual.js`: reagrega 240.918 registros mensuales → 9.096 instalaciones únicas con suma anual de toneladas.
- Salida: `sinader-2024-annual.geojson` (~6 MB).

#### Fase 2 — Pipeline Python
- Directorio `risk_pipeline/` con `config.py`, `generate_risk.py`, `requirements.txt`.
- Raster multicriterio a 200 m/px: decaimiento exponencial, normalización log, factor por rubro (19 categorías), ponderación 50/30/20.
- Calibración automática de SCALE (p95 → 85).
- Estadísticas zonales por humedal (p95 del raster dentro del polígono).
- Salidas: `risk_raster.png` (256 KB RGBA), `risk_raster.tif` (7 MB float32), `risk_stats.json` (234 KB).

#### Fases 3-4 — Visor: raster + subsubcuencas
- Capa raster como `image` source de MapLibre.
- Capa de subsubcuencas con bordes suaves cyan.
- Toggles de capas en panel izquierdo.

#### Fases 5-6 — Panel de detalle + stats globales
- Click en humedal: panel de detalle con scorecard, métricas, subsubcuencas, rubros.
- Stats globales desde `risk_stats.json`.
- Histograma global por categoría.

#### Fase 7-8 — Exportación + eliminación modelo antiguo
- Export enriquecido con stats de riesgo.
- Eliminación completa de `executeRiskAnalysis` y capas de buffer.

#### Reorganización de archivos
- Estructura: `data/`, `scripts/`, `docs/`, `risk_pipeline/`.
- Archivos renombrados a kebab-case.
- Actualización de todos los paths en código.

### Archivos creados
- `aggregate-sinader-annual.js` → `scripts/`
- `risk_pipeline/config.py`, `generate_risk.py`, `requirements.txt`, `README.md`
- `package.json`

### Archivos modificados
- `index.html` (cambios sustanciales)
- `.gitignore`, `README.md`

### Problemas detectados
- `subsubcuencas_nombres` vacío en `risk_stats.json` (estructura de dict inconsistente entre `build_analysis_units` y `zonal_stats`).
- Toggle de raster no sincronizaba con checkbox al cargar la capa asíncronamente.

### Soluciones aplicadas
- Unificación de estructura: `humedal_subsubcuencas` como dict anidado `{hid: {ids, nombres}}`.
- Sincronización de visibilidad de capa raster con checkbox al crearla.

---

## Etapa 5 — Fix GitHub Pages

**Commit:** `e2dedde` · **Fecha:** 2026-06-23

### Objetivo
Corregir el funcionamiento del visor en GitHub Pages (humedales negros, SINADER 404, riesgo no funcionaba).

### Problema detectado
Los archivos generados (`risk_stats.json`, `sinader-2024-annual.geojson`, `risk_raster.png`) estaban en `.gitignore`, por lo que no existían en GitHub Pages. En localhost funcionaba porque los archivos existían en disco.

### Solución aplicada
- Desbloquear del `.gitignore` los 3 archivos críticos para el visor (234 KB + 6 MB + 256 KB).
- Añadir `.nojekyll` para bypass de procesamiento Jekyll.
- Mantener ignorados los datos pesados no consumidos por el visor (`sinader-2024.geojson` 395 MB, Excel, etc.).

### Archivos modificados
- `.gitignore`
- `.nojekyll` (creado)

---

## Etapa 6 — Correcciones y mejoras funcionales

**Commit:** pendiente · **Fecha:** 2026-06-23

### Objetivo
Implementar 7 correcciones/mejoras solicitadas por el usuario.

### Cambios implementados

#### 1. Tooltip de emisiones mejorado
- Popup de puntos SINADER ahora muestra "Toneladas emitidas: X t/año" con etiqueta explícita y unidad.

#### 2. Clusters con suma de toneladas
- `clusterProperties: { tons: ['+', ['to-number', ['get', 'cantidad_toneladas'], 0]] }` en la source.
- `text-field` del cluster muestra toneladas formateadas (`1.2M t`, `45k t`, `120 t`).
- Color y radio del cluster ahora escalan por toneladas acumuladas.

#### 3. Corrección de subsubcuencas en panel de riesgo
- Bug: `build_analysis_units` retornaba dict plano `{hid: [ids]}` pero `zonal_stats` esperaba `{hid: {ids, nombres}}`.
- Fix: unificación a estructura anidada con nombres incluidos.
- Regeneración del pipeline con nombres reales de subsubcuencas.

#### 4. Toggle de Superficie de Riesgo
- Sincronización de visibilidad de `risk-raster-layer` con checkbox al crear la capa (caso asíncrono).

#### 5. Desglose explicativo del riesgo
- Enriquecimiento de `risk_stats.json` con factores detallados por humedal: `factor_emisiones`, `factor_actividad`, `factor_distancia`, contribuciones ponderadas, aporte total, τ.
- Scorecard clicable que despliega panel con barras de contribución relativa por factor.

#### 6. Selector de mapa base
- 3 opciones: Oscuro (CARTO dark), Satélite (Esri World Imagery), Claro (CARTO light).
- Cambio inmediato via `setTiles()` en la source existente.
- UI de botones con estado activo visible.

#### 7. Filtros en panel superior
- `active-filters-panel` y `filter-modal` movidos del aside izquierdo al panel superior (main).
- Filtros activos en barra horizontal compacta bajo la barra de control.
- Modal de filtro como overlay centrado absoluto.

### Archivos modificados
- `index.html` (UI + JS)
- `risk_pipeline/generate_risk.py` (factores explicativos + fix subsubcuencas)
- `data/risk_stats.json` (regenerado)
- `README.md` (actualizado)
