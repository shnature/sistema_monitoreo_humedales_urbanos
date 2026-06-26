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

---

## Etapa 7 — Optimización de UX/UI y Documentación Metodológica

**Commit:** pendiente · **Fecha:** 2026-06-25

### Objetivo
Resolver problemas de diseño, usabilidad, rendimiento y consistencia técnica detectados en el visor de humedales urbanos, y crear el documento metodológico del modelo de riesgo.

### Cambios implementados
- **Inicialización automática**: El mapa se inicializa y carga los datos automáticamente al cargar la página (`DOMContentLoaded`), ocultando el placeholder por defecto.
- **Botón "Restaurar vista"**: El botón original de inicialización manual se reconvirtió para permitir al usuario centrar y restablecer la vista de cámara en la extensión nacional completa.
- **Badge de conexión fluido**: Se ajustó el estado inicial del badge superior a `INICIALIZANDO...`, pasando a `CONECTADO` de forma limpia tras la carga de datos.
- **Filtros adaptados e inteligentes**: El modal de filtros ahora se adapta al tipo de dato. Oculta el input de texto libre para campos categóricos (comunas, regiones, etc.) mostrando exclusivamente el dropdown de opciones válidas para evitar errores de escritura. Para el área, muestra el input numérico y oculta el dropdown.
- **Normalización de búsquedas**: Se incorporó normalización unicode (eliminación de tildes y mayúsculas) en la lógica del filtrado para evitar fallos de coincidencia de texto.
- **Tolerancia de clic**: Se implementó una caja de consulta espacial de 8x8 píxeles alrededor de las coordenadas de clic del usuario para facilitar la selección de polígonos estrechos o pequeños.
- **Leyendas colapsables**: Se agregaron cabeceras colapsables a las leyendas del aside izquierdo, reduciendo la saturación vertical.
- **Contraste dinámico**: Se modificaron las propiedades de pintura de la capa de humedales para oscurecer y engrosar los contornos cuando el mapa base claro está activo, asegurando su visibilidad.
- **Corrección bilinear de MapLibre**: Se corrigió el valor de la propiedad `'raster-resampling'` a `'linear'` en el estilo del raster de riesgo para eliminar la advertencia de validación en la consola del navegador.
- **Limpieza de código legacy**: Se removió el botón `#btn-buffer` y los eventos obsoletos asociados de buffers en cliente.
- **Metodología**: Se redactó el archivo `METODOLOGIA_RIESGO.md` detallando las variables del modelo multicriterio (distancia decay, emisiones log, rubro) y sus ecuaciones matemáticas correspondientes.

### Archivos modificados
- `index.html` (UI + JS)
- `DESARROLLO_LOG.md` (este archivo)
- `README.md` (documentación de inicialización y filtros)

### Archivos creados
- `METODOLOGIA_RIESGO.md` (especificación metodológica en raíz)

### Problemas detectados y soluciones aplicadas
- **Conflicto de puertos en pruebas**: Se detectó que el puerto 8000 estaba en uso por instancias huérfanas de servidores previos que servían la versión desactualizada de la aplicación. Se mataron los procesos en el puerto 8000 mediante PowerShell antes de levantar un servidor local limpio, validando exitosamente el comportamiento de la nueva versión.
- **ReferenceError btnInitMap**: Al encapsular la carga del mapa en la función `initializeMap`, la variable `btnInitMap` se referenciaba antes de su declaración. Se corrigió declarándola globalmente a nivel de `DOMContentLoaded`.

---

## Etapa 8 — Corrección de franja oscura y optimización del raster de riesgo

**Commit:** pendiente · **Fecha:** 2026-06-25

### Objetivo
Eliminar una franja oscura persistente en el mapa causada por textura WebGL sobredimensionada, y realizar ajustes menores de UI.

### Cambios implementados
- **Corrección raíz de franja oscura**: El PNG del raster de riesgo se generaba a 200 m/px (2067 × 19559 px), excediendo el límite máximo de textura WebGL (~16384 px en desktop, ~8192 en mobile). MapLibre GL truncaba o corrompía la textura generando una banda oscura horizontal. Se aumentó `RESOLUCION_M` de 200 a 600 en `risk_pipeline/config.py`, resultando en un PNG de 689 × 6520 px, dentro de límites seguros.
- **Removido `{r}` de URLs de tiles CARTO**: El parámetro de retina tiles (`{r}`) en las URLs de basemaps (`dark_all`, `light_all`) causaba que MapLibre GL solicitara tiles `@2x` (512 px) con `tileSize: 256`, generando descuadres visuales. Se eliminó de los 3 lugares donde se usaba (inicialización del mapa + selector de mapa base).
- **`raster-fade-duration: 0`**: Agregado a las capas raster del basemap y del riesgo para eliminar artefactos de transición entre tiles.
- **CSS y layout del mapa**: Se eliminaron las clases `flex items-center justify-center` del div `#map` al inicializar (para que el mapa ocupe el 100%), se fijó `background: #020617` en el contenedor, y se forzó `.maplibregl-canvas-container` con el mismo fondo. Se agregó handler `window.resize` → `mapInstance.resize()`.
- **Orbes decorativos**: Se movieron detrás del mapa con `-z-10` y `pointer-events-none` para evitar interferencia visual.
- **UI**: Se cambió el humedal de centrado inicial de "Rio Maipo, de Isla de Maipo" a "Los Maitenes - Campiche". Se removió la capa "Superficie de Riesgo (raster)" del panel de control (raster ahora invisible por defecto). Se eliminó "2024" de "Emisiones de residuos 2024".
- **Pipeline regenerado**: `risk_stats.json` y `risk_raster.png` regenerados con `RESOLUCION_M = 600`.

### Archivos modificados
- `index.html` (UI + correcciones de mapa)
- `risk_pipeline/config.py` (RESOLUCION_M: 200 → 600)
- `risk_pipeline/generate_risk.py` (alpha Muy Bajo: 60 → 0)
- `risk_pipeline/output/risk_raster.png` (regenerado, 262 KB → 48 KB)
- `data/risk_stats.json` (regenerado)
- `DESARROLLO_LOG.md` (este archivo)
- `README.md` (documentación actualizada en etapa 7)

### Problemas detectados y soluciones aplicadas
- **Franja oscura en el mapa**: Diagnosticada como textura WebGL sobredimensionada. El PNG del raster a 200 m/px alcanzaba 19559 px de alto, superando el límite GL_MAX_TEXTURE_SIZE. Solución: aumentar resolución a 600 m/px para mantener la textura bajo 8192 px.
- **Sintaxis JavaScript rota**: Una llave `}` duplicada en `initializeMap()` cerraba la función prematuramente, impidiendo la creación del mapa. Corregido.
- **Servidores HTTP huérfanos**: Múltiples instancias de `py -m http.server` acumuladas en el puerto 8000 impedían servir la versión actualizada. Se limpiaron con `Stop-Process`.

