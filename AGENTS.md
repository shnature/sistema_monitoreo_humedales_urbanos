# AGENTS.md — Instrucciones operativas para agentes de desarrollo

Este documento define las reglas obligatorias para cualquier agente (humano o IA) que trabaje sobre el proyecto **Sistema de Monitoreo de Humedales Urbanos** (GEOAI).

---

## 1. Lectura obligatoria previa

Antes de comenzar a trabajar en el proyecto, revisar obligatoriamente:

1. **`README.md`** — descripción general, arquitectura, cómo usar, estructura de archivos.
2. **`DESARROLLO_LOG.md`** — historial cronológico de cambios, problemas detectados y soluciones aplicadas.

---

## 2. Principio KISS

Aplicar estrictamente el principio **KISS (Keep It Simple, Stupid)** en todas las implementaciones:

- El visor es un **único archivo `index.html`** con HTML+CSS+JS embebidos. No fragmentar en múltiples archivos sin justificación arquitectónica clara.
- **Prohibido** usar frameworks de JS (React, Vue, Angular, etc.). Solo Vanilla JS.
- **Prohibido** escribir CSS personalizado o etiquetas `<style>`. Usar exclusivamente clases de Tailwind CSS via CDN.
- Importar librerías externas (MapLibre, Turf, Chart.js, shp-write) via CDN en el `<head>`.
- El rigor se aplica exclusivamente a la gestión territorial y los datos, no a la programación.

---

## 3. Buenas prácticas

### Diseño de software
- Funciones pequeñas y con responsabilidad única.
- Nombres descriptivos en español o inglés, consistentes con el código existente.
- Evitar estado global mutable innecesario; preferir closures y paso de parámetros.

### Mantenibilidad
- Comentar solo lo necesario (bloques funcionales, decisiones no obvias). NO añadir comentarios obvios.
- Eliminar código muerto al detectarlo (variables sin uso, funciones nunca llamadas, imports huérfanos).
- Mantener el `.gitignore` actualizado al añadir nuevos artefactos generables.

### Legibilidad
- Indentación consistente (4 espacios en Python, 2 en JS dentro del HTML).
- Líneas de máximo ~120 caracteres cuando sea posible.
- Separar bloques funcionales con comentarios de sección (`// ===...`).

### Modularidad
- Centralizar configuración en objetos (`RISK_CONFIG` en `index.html`, `config.py` en el pipeline).
- Reutilizar helpers compartidos (`getFilteredHumedales`, `ensureSinaderLoaded`) en vez de duplicar lógica.
- Los scripts Node usan `path.join(__dirname, '..', 'data', ...)` para resolver paths desde `scripts/`.

### Escalabilidad razonable
- El pipeline Python precomputa resultados pesados; el visor solo los consume.
- No añadir cómputo pesado al cliente (rasterización, álgebra de mapas). Eso vive en Python.
- Mantener los archivos generados pequeños para GitHub Pages (<10 MB cada uno).

---

## 4. Evitar sobreingeniería

- No añadir abstracciones, capas o interfaces que no se necesiten ahora.
- No introducir dependencias nuevas sin justificación clara y verificación de compatibilidad.
- No crear sistemas de build, bundlers o transpilers. El proyecto se sirve como archivos estáticos.
- No añadir tests automatizados complejos; validación manual con servidor HTTP local es suficiente para este proyecto.

---

## 5. Gestión de Git — PROHIBIDO auto-commitear

**No realizar commits automáticamente bajo ninguna circunstancia.**

### Antes de commitear, solicitar autorización explícita del usuario para:
- Crear commits.
- Modificar el historial Git (`amend`, `rebase`, `reset`).
- Realizar `push` al repositorio remoto.
- Forzar push (`--force`).

### Al commitear (con autorización):
- Revisar `git status`, `git diff` y `git log` antes.
- Stagear solo los archivos relevantes, nunca secrets ni archivos generables no intencionales.
- Escribir mensajes descriptivos, en español o inglés, consistentes con el historial.
- Verificar que los archivos en `.gitignore` no se stageen.

---

## 6. Decisiones de diseño

Ante dudas de diseño o implementación:

1. **Priorizar soluciones simples** alineadas con la arquitectura existente.
2. **Revisar `DESARROLLO_LOG.md`** para conocer decisiones previas y problemas ya resueltos.
3. **Mantener consistencia** con el código existente (nomenclatura, estilos, patrones).
4. Si una decisión es significativa, **documentarla en `DESARROLLO_LOG.md`**.

---

## 7. Actualización de documentación

Ante modificaciones significativas (nuevas funcionalidades, cambios de arquitectura, correcciones de bugs importantes):

1. **Actualizar `README.md`** para reflejar:
   - Nuevas funcionalidades.
   - Cambios de comportamiento.
   - Instrucciones de uso actualizadas.
   - Modificaciones de arquitectura o configuración.

2. **Actualizar `DESARROLLO_LOG.md`** añadiendo una nueva etapa con:
   - Fecha o referencia temporal.
   - Objetivo de la tarea.
   - Cambios implementados.
   - Archivos modificados.
   - Problemas detectados y soluciones aplicadas.

---

## 8. Estructura del proyecto (referencia rápida)

```
GEOAI/
  index.html                          ← Visor (raíz, servir via HTTP)
  package.json                        ← Scripts npm
  README.md, DESARROLLO_LOG.md, AGENTS.md
  .nojekyll                           ← Bypass Jekyll para GitHub Pages

  data/                               ← Datos geoespaciales
    humedales-urbanos.geojson         (versionado)
    subsubcuencas-chile.geojson       (versionado)
    sinader-2024-annual.geojson       (versionado, generado)
    risk_stats.json                   (versionado, generado)
    sinader-2024.geojson              (gitignored, 395 MB)

  scripts/                            ← Scripts Node de procesamiento
    aggregate-sinader-annual.js
    convert-excel-to-geojson.js
    optimize-geojson.js

  risk_pipeline/                      ← Pipeline Python de riesgo
    config.py, generate_risk.py, requirements.txt
    cache/                            (gitignored)
    output/                           (risk_raster.png versionado, .tif gitignored)

  docs/                               ← Documentación de specs
    actualizacion-modelo-riesgo.md
    contrato.md
```

---

## 9. Comandos útiles

```bash
# Servir el visor localmente
py -m http.server 8000

# Regenerar SINADER anual
npm run aggregate-annual

# Regenerar pipeline de riesgo
py risk_pipeline/generate_risk.py

# Verificar sintaxis JS extraído
node --check <archivo.js>
```

---

## 10. Reglas de oro

1. **KISS siempre.** Si una solución es compleja, probablemente hay una más simple.
2. **No auto-commitear.** Solicitar autorización explícita.
3. **Documentar cambios significativos** en README y DESARROLLO_LOG.
4. **No romper GitHub Pages.** Los archivos que el visor carga en runtime deben estar versionados (no en `.gitignore`).
5. **Mantener el principio de un solo archivo** para el visor (`index.html`).
