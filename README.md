# Sistema de Monitoreo de Humedales Urbanos

[![Estado](https://img.shields.io/badge/estado-activo-10b981)]()
[![Stack](https://img.shields.io/badge/stack-vanilla_JS_%2B_MapLibre_GL-06b6d4)]()
[![Datos](https://img.shields.io/badge/datos-Emisiones_%2B_Humedales-f59e0b)]()

Sistema de monitoreo territorial para la visualización, filtrado y análisis geoespacial de humedales urbanos y fuentes de emisiones de residuos en Chile. Construido con principios **KISS** (Keep It Simple, Stupid): una sola página HTML, sin frameworks ni dependencias complejas de build.

---

##  Capas disponibles

| Capa | Origen | Features | Campo Coloreado por Defecto |
|------|--------|----------|-----------------------------|
| **Humedales Urbanos** | Ministerio del Medio Ambiente | 107 polígonos | Relleno y borde blanco/gris |
| **Emisiones de residuos 2024** | CKAN / RETC (SINADER) | 9,097 puntos | `cantidad_toneladas` (Escala continua) |

---

##  Funcionalidades Principales

###  Panel de Control Superior (`#top-control-bar`)
- **Inicializar mapa:** Botón para arrancar el visor cartográfico MapLibre.
- **Análisis de Riesgo:** Botón de acceso directo para calcular zonas de riesgo e intersecciones.
- **Filtros Integrados:** Los chips de filtros (**región**, **comuna**, **área**, **nombre**, **proceso**) están integrados horizontalmente en la barra superior para optimizar el espacio de visualización del mapa.
- **Estado de Red:** Monitor dinámico de conexión con el motor cartográfico.

###  Panel de Leyendas (Lateral Izquierdo)
- **Humedales Urbanos:** Leyenda estática que muestra los estados de polígonos declarados (gris claro) y filtrados/resaltados (blanco brillante).
- **Emisiones de residuos:** Leyenda dinámica que colorea por defecto los puntos industriales según la **Cantidad de Toneladas** con una escala de 5 pasos en MapLibre:
  * `≤ 10 t` -> Celeste claro (`#cffafe`)
  * `10 - 100 t` -> Cyan (`#06b6d4`)
  * `100 - 1,000 t` -> Verde Esmeralda (`#10b981`)
  * `1,000 - 10,000 t` -> Ámbar (`#f59e0b`)
  * `> 10,000 t` -> Magenta (`#d946ef`)
  * Permite cambiar la leyenda de forma dinámica a **Rubro** o **Tipo de Tratamiento** mediante el selector.
- **Riesgo de Contaminación:** Leyenda de 5 niveles graduados en tonos rojos que aparece automáticamente al realizar el análisis.

###  Análisis de Riesgo de Contaminación (Pestaña "Riesgo" - Panel Derecho)
- Generación automática de buffer fijo de **2 kilómetros** alrededor de cada humedal.
- Detección automática de intersecciones con establecimientos de la capa de Emisiones.
- Escala de color de relleno y bordes en tonos rojos basada en el puntaje de riesgo de 0 a 100 (Muy Bajo a Muy Alto).
- **Estadísticas de Riesgo:**
  - Métricas acumuladas: Riesgo promedio, riesgo máximo registrado, total de intersecciones y el humedal más crítico.
  - **Botón Centrar en Humedal Crítico:** Panea y enfoca el mapa automáticamente con un zoom regional idóneo (`maxZoom: 12`) sobre el elemento con mayor riesgo calculado.
  - Histograma de distribución cuantitativa de las categorías de riesgo desarrollado en Chart.js.

###  Navegación e Interacción
- **Centrado automático inicial:** Al inicializar el mapa, la cámara realiza una suave transición lenta (4.5s) que enfoca directamente el humedal **"Rio Maipo, de Isla de Maipo"**.
- **Permanencia de Vista:** El cálculo del análisis de riesgo no altera la vista del mapa del usuario, permitiendo mantener intacto el zoom y el encuadre actuales.

###  Exportación de Resultados (Cumplimiento DBF)
- Descarga de resultados en formatos **GeoJSON** y **Shapefile (ZIP)**.
- **Corrección de límites DBF:** Incluye un formateador en JavaScript que trunca, sanitiza y mapea las claves de las propiedades a un máximo de 10 caracteres (ej. `cod_humedal` -> `cod_humed`), previene duplicados por colisión e impide errores o fallos en programas GIS tradicionales.

---

##  Tecnologías

| Librería | Uso |
|----------|-----|
| [MapLibre GL JS 4.3](https://maplibre.org/) | Motor de renderizado cartográfico |
| [Turf.js 6](https://turfjs.org/) | Cálculos geoespaciales (buffer, bbox, intersección) |
| [Chart.js 4.4](https://www.chartjs.org/) | Gráficos y histogramas descriptivos |
| [Tailwind CSS](https://tailwindcss.com/) | Estilo visual con Tailwind CDN |
| [shp-write](https://github.com/mapbox/shp-write) | Generador de Shapefile (ZIP) en cliente |

---

##  Cómo usar

1. Servir los archivos localmente mediante un servidor web:
   ```bash
   # Servir con Python
   python -m http.server 8000
   
   # O con Node.js
   npx http-server -p 8000 -c-1
   ```
2. Abrir `http://localhost:8000` en tu navegador.
3. Hacer clic en **Inicializar mapa**.

---

##  Estructura de Archivos

```
visor-territorial-geoai/
  index.html                             ← Aplicación completa (HTML, CSS y JS)
  Humedales Urbanos.geojson              ← Capa base de humedales
  sinader-2024-lite.geojson              ← Capa base de emisiones optimizada
  convert-excel-to-geojson.js             ← Conversor de datos
  optimize-geojson.js                     ← Script de optimización de datos
  .gitignore
```

---

##  Licencia

MIT — [Ministerio del Medio Ambiente](https://mma.gob.cl) datos abiertos
