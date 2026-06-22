# Visor Territorial GEOAI

[![Estado](https://img.shields.io/badge/estado-activo-10b981)]()
[![Stack](https://img.shields.io/badge/stack-vanilla_JS_%2B_MapLibre_GL-06b6d4)]()
[![Datos](https://img.shields.io/badge/datos-SINADER_%2B_Humedales-f59e0b)]()

Sistema de monitoreo territorial para visualización y análisis geoespacial de datos ambientales de Chile. Construido con principios **KISS** (Keep It Simple, Stupid): una sola página HTML, sin frameworks ni dependencias de build.

---

##  Capas disponibles

| Capa | Origen | Features | Vista previa |
|------|--------|----------|--------------|
| **Humedales Urbanos** | Ministerio del Medio Ambiente | 107 polígonos | ▓▓▓▓ |
| **SINADER 2024** | CKAN / RETC | 9,097 puntos | ●●●● |

---

##  Funcionalidades

###  Filtros acumulativos
- Filtra por **región**, **comuna**, **área**, **nombre** o **proceso**
- Múltiples filtros simultáneos con zoom automático
- Resaltado visual blanco minimalista

###  Análisis de Buffer
- Buffer configurable en metros con **Turf.js**
- Opción de **disolver** polígonos
- Exportación a **GeoJSON** y **Shapefile**

###  Gráficos analíticos
- Distribución por región, rubro y tipo de tratamiento
- **Chart.js** con estética glassmorphism oscura
- Donut charts y barras horizontales

###  Exportación
- Descarga de buffers en **GeoJSON** y **Shapefile** (shpwrite)

---

##  Tecnologías

| Librería | Uso |
|----------|-----|
| [MapLibre GL JS 4.3](https://maplibre.org/) | Motor de renderizado cartográfico |
| [Turf.js 6](https://turfjs.org/) | Cálculos geoespaciales (buffer, bbox) |
| [Chart.js 4.4](https://www.chartjs.org/) | Gráficos estadísticos |
| [Tailwind CSS](https://tailwindcss.com/) | Estilos utility-first vía CDN |
| [shpwrite](https://github.com/wavded/shpwrite) | Exportación Shapefile |

---

##  Cómo usar

```bash
# Clonar el repositorio
git clone https://github.com/opencode/visor-territorial-geoai.git

# Servir localmente
npx http-server -p 8000 -c-1

# O con Python
python -m http.server 8000
```

Abrir `http://localhost:8000` y hacer clic en **INICIALIZAR MAPLIBRE**.

---

##  Estructura

```
visor-territorial-geoai/
  index.html                             ← Aplicación completa
  Humedales Urbanos.geojson              ← Capa de humedales (3.5 MB)
  convert-excel-to-geojson.js             ← Script conversión Excel → GeoJSON
  optimize-geojson.js                     ← Script deduplicación
  sinader-2024-lite.geojson              ← Capa SINADER optimizada (7 MB)
  .gitignore
```

---

##  Datos

- **Humedales Urbanos**: 107 humedales reconocidos por el MMA con datos de región, comuna, área y proceso de declaración
- **SINADER 2024**: 241,294 declaraciones del Sistema Nacional de Declaración de Residuos, deduplicadas a 9,097 establecimientos únicos

---

##  Licencia

MIT — [Ministerio del Medio Ambiente](https://mma.gob.cl) datos abiertos
