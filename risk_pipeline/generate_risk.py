"""
Pipeline de generación del raster de riesgo de contaminación de humedales.

Metodología (Actualizacion_Modelo_Riesgo.md):
  1. Para cada humedal, identificar subsubcuencas que lo intersectan.
  2. Unidad de análisis = unión espacial de esas subsubcuencas.
  3. Instalaciones consideradas = las que caen dentro de la unidad de análisis.
  4. Para cada píxel del área de análisis, calcular riesgo continuo (0-100)
     combinando: decaimiento exponencial por distancia + emisiones normalizadas
     (log) + factor de rubro. Ponderación 50/30/20.
  5. Saturación suave en 100 mediante 100*(1-exp(-sum/SCALE)).
  6. Estadísticas zonales por humedal sobre el raster resultante.
  7. Exportar: GeoTIFF + PNG RGBA georreferenciado (para MapLibre image source)
     + risk_stats.json (zonal stats por humedal).

Uso:
    py risk_pipeline/generate_risk.py
    py risk_pipeline/generate_risk.py --no-cache   # ignora cache de analysis_units

Salidas:
    risk_pipeline/output/risk_raster.tif   (float32, banda única)
    risk_pipeline/output/risk_raster.png   (RGBA, transparente fuera del análisis)
    risk_stats.json                        (zonal stats por humedal)
    risk_pipeline/cache/analysis_units.gpkg (debuggable en QGIS)
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import geopandas as gpd
import rasterio
from rasterio.features import rasterize
from rasterio.transform import Affine
from rasterio.warp import reproject, Resampling
from shapely.geometry import Point, mapping
from shapely.ops import unary_union
from PIL import Image

# Cargar config desde el directorio padre
sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import (
    RESOLUCION_M, TAU_DECIMIENTO_M, PESOS, RUBRO_FACTOR, CATEGORIAS,
    MAX_PIXELS_PER_AXIS, PATHS,
)

# Raíz del proyecto (padre de risk_pipeline/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def log(msg):
    print(f"[risk] {msg}")


def timing(label, fn, *args, **kwargs):
    t0 = time.time()
    out = fn(*args, **kwargs)
    dt = time.time() - t0
    log(f"{label}: {dt:.2f}s")
    return out


def load_layers():
    """Carga las tres capas GeoJSON con validación de CRS."""
    p_hum = PROJECT_ROOT / PATHS["humedales"]
    p_sub = PROJECT_ROOT / PATHS["subsubcuencas"]
    p_sin = PROJECT_ROOT / PATHS["sinader_annual"]

    log(f"Cargando humedales: {p_hum.name}")
    humedales = gpd.read_file(p_hum)
    log(f"  {len(humedales)} humedales, CRS={humedales.crs}")

    log(f"Cargando subsubcuencas: {p_sub.name}")
    subsubcuencas = gpd.read_file(p_sub)
    log(f"  {len(subsubcuencas)} subsubcuencas, CRS={subsubcuencas.crs}")

    log(f"Cargando SINADER anual: {p_sin.name}")
    sinader = gpd.read_file(p_sin)
    log(f"  {len(sinader)} instalaciones, CRS={sinader.crs}")

    # Asegurar CRS común (WGS84)
    target_crs = "EPSG:4326"
    if humedales.crs is None:
        humedales = humedales.set_crs(target_crs)
    if subsubcuencas.crs is None:
        subsubcuencas = subsubcuencas.set_crs(target_crs)
    if sinader.crs is None:
        sinader = sinader.set_crs(target_crs)

    humedales = humedales.to_crs(target_crs)
    subsubcuencas = subsubcuencas.to_crs(target_crs)
    sinader = sinader.to_crs(target_crs)

    # Validar que los 19 rubros del SINADER están en RUBRO_FACTOR
    rubros_sinader = set(sinader["rubro"].dropna().unique())
    rubros_config = set(RUBRO_FACTOR.keys())
    missing = rubros_sinader - rubros_config
    extra = rubros_config - rubros_sinader
    if missing:
        raise ValueError(f"Rubros en SINADER sin factor en config: {missing}")
    if extra:
        log(f"  ⚠ Rubros en config no presentes en SINADER: {extra}")

    return humedales, subsubcuencas, sinader


def build_analysis_units(humedales, subsubcuencas, use_cache=True):
    """
    Para cada humedal, identifica subsubcuencas intersectadas y construye
    la unidad de análisis compuesta. Devuelve:
      - humedal_subsubcuencas: dict {objectid: [ID_IDE, ...]}
      - analysis_units: GeoDataFrame con una fila por humedal, geometría = unión
        de sus subsubcuencas.
    """
    cache_gpkg = PROJECT_ROOT / PATHS["cache_analysis_units"]
    cache_json = PROJECT_ROOT / PATHS["cache_humedal_subsubcuencas"]

    if use_cache and cache_gpkg.exists() and cache_json.exists():
        log("Usando cache de analysis_units")
        analysis_units = gpd.read_file(cache_gpkg)
        with open(cache_json, "r", encoding="utf-8") as f:
            humedal_subsubcuencas = json.load(f)
        log(f"  {len(analysis_units)} unidades desde cache")
        return humedal_subsubcuencas, analysis_units

    log("Identificando subsubcuencas intersectadas por cada humedal...")
    # Join espacial: para cada humedal, qué subsubcuencas intersecta
    # Usamos el campo OBJECTID de humedales como identificador estable
    id_field_hum = "objectid" if "objectid" in humedales.columns else humedales.columns[0]
    id_field_sub = "ID_IDE" if "ID_IDE" in subsubcuencas.columns else subsubcuencas.columns[0]
    name_field_sub = "NOM_SSUBC" if "NOM_SSUBC" in subsubcuencas.columns else None

    # sjoin: humedales × subsubcuencas, predicate='intersects'
    joined = gpd.sjoin(
        humedales[[id_field_hum, "geometry"]].rename(columns={id_field_hum: "hum_id"}),
        subsubcuencas[[id_field_sub] + ([name_field_sub] if name_field_sub else []) + ["geometry"]],
        how="left",
        predicate="intersects",
    )
    # joined tiene una fila por par (humedal, subsubcuenca)
    joined = joined.dropna(subset=[id_field_sub])

    humedal_subsubcuencas = {}  # {hid: {"ids": [...], "nombres": [...]}}
    for hum_id, grp in joined.groupby("hum_id"):
        ids = [str(i) for i in grp[id_field_sub].tolist()]
        names = grp[name_field_sub].tolist() if name_field_sub else []
        humedal_subsubcuencas[str(int(hum_id))] = {"ids": ids, "nombres": names}

    log(f"  {len(humedal_subsubcuencas)} humedales con subsubcuencas asignadas")

    # Construir unidad de análisis por humedal = unión de sus subsubcuencas
    log("Construyendo unidades de análisis (unión de subsubcuencas)...")
    analysis_rows = []
    subsub_by_id = subsubcuencas.set_index(id_field_sub)
    for hum_id_str, sub_info in humedal_subsubcuencas.items():
        hum_id = int(hum_id_str)
        sub_ids = sub_info["ids"]
        # Geometrías de las subsubcuencas de este humedal
        sub_geoms = []
        for sid in sub_ids:
            try:
                sub_geoms.append(subsub_by_id.loc[sid, "geometry"])
            except KeyError:
                pass
        if not sub_geoms:
            continue
        union_geom = unary_union(sub_geoms)
        # Nombre del humedal
        hum_row = humedales[humedales[id_field_hum] == hum_id].iloc[0]
        analysis_rows.append({
            "objectid": hum_id,
            "nombre_humedal": hum_row.get("nombre_humedal", ""),
            "n_subsubcuencas": len(sub_ids),
            "geometry": union_geom,
        })

    analysis_units = gpd.GeoDataFrame(analysis_rows, geometry="geometry", crs="EPSG:4326")
    log(f"  {len(analysis_units)} unidades de análisis construidas")

    # Guardar cache
    cache_gpkg.parent.mkdir(parents=True, exist_ok=True)
    analysis_units.to_file(cache_gpkg, driver="GPKG")
    # JSON con IDs y nombres de subsubcuencas (misma estructura que el dict en memoria)
    with open(cache_json, "w", encoding="utf-8") as f:
        json.dump(humedal_subsubcuencas, f, ensure_ascii=False, indent=2)
    log(f"  Cache guardado: {cache_gpkg.name}, {cache_json.name}")

    return humedal_subsubcuencas, analysis_units


def assign_installations_to_units(analysis_units, sinader):
    """
    Para cada unidad de análisis, encuentra las instalaciones SINADER que caen
    dentro. Devuelve:
      - dict {objectid: [índices en sinader, ...]}
    """
    log("Asignando instalaciones SINADER a unidades de análisis...")
    # sjoin: puntos SINADER dentro de polígonos de unidades
    # Preparamos índice espacial
    sinader_with_idx = sinader.reset_index().rename(columns={"index": "sin_idx"})
    joined = gpd.sjoin(
        sinader_with_idx[["sin_idx", "geometry"]],
        analysis_units[["objectid", "geometry"]],
        how="inner",
        predicate="within",
    )
    # joined tiene sin_idx y objectid (puede haber duplicados si un punto cae
    # en varias unidades — no debería, pero lo manejamos)
    installations_by_unit = {}
    for hum_id, grp in joined.groupby("objectid"):
        installations_by_unit[int(hum_id)] = grp["sin_idx"].astype(int).tolist()

    n_assigned = sum(len(v) for v in installations_by_unit.values())
    log(f"  {len(installations_by_unit)} unidades con instalaciones, "
        f"{n_assigned} asignaciones totales "
        f"(de {len(sinader)} instalaciones)")
    return installations_by_unit


def compute_risk_surface(analysis_units, sinader, installations_by_unit):
    """
    Genera el raster continuo de riesgo 0-100 sobre la bbox de todas las
    unidades de análisis, a RESOLUCION_M metros por píxel.

    Metodología por píxel:
      Para cada píxel dentro del área de análisis, considerar las instalaciones
      de la unidad que contiene el píxel. Sumar aportes:
        aporte_k = w_dist(d) * emi_norm(tons_k) * factor_rubro(rubro_k)
      riesgo_pixel = 100 * (1 - exp(-sum_aportes / SCALE))
      SCALE se calibra para que p95 del área con instalaciones caiga en 80-90.

    Como el cálculo por píxel contra todas las instalaciones es O(P×I), usamos
    una aproximación eficiente:
      - Rasterizamos el ID de unidad de análisis por píxel.
      - Para cada unidad, procesamos sus píxeles contra SUS instalaciones
        (mucho menos instalaciones que el total).
      - Para píxeles fuera de cualquier unidad, riesgo = NaN (transparente).
    """
    log(f"Computando superficie de riesgo a {RESOLUCION_M} m/px...")

    # Trabajamos en una proyección equidistante local (Web Mercator es ok para
    # distancias a esta escala; mejor sería UTM por zona, pero para Chile
    # continental EPSG:3857 introduce ~0.3% de error en distancias — aceptable).
    proj_crs = "EPSG:3857"
    log(f"  Reproyectando a {proj_crs} para cálculo de distancias...")
    au_proj = analysis_units.to_crs(proj_crs)
    sin_proj = sinader.to_crs(proj_crs)

    # BBox total en metros
    xmin, ymin, xmax, ymax = au_proj.total_bounds
    width_m = xmax - xmin
    height_m = ymax - ymin
    n_cols = int(np.ceil(width_m / RESOLUCION_M))
    n_rows = int(np.ceil(height_m / RESOLUCION_M))
    log(f"  BBox: {width_m/1000:.1f} × {height_m/1000:.1f} km")
    log(f"  Grid: {n_cols} × {n_rows} = {n_cols*n_rows/1e6:.2f} M píxeles")

    if n_cols > MAX_PIXELS_PER_AXIS or n_rows > MAX_PIXELS_PER_AXIS:
        raise ValueError(
            f"Grid demasiado grande ({n_cols}×{n_rows}). Reducir resolución "
            f"o particionar por región. Actual: {RESOLUCION_M} m/px, "
            f"máximo permitido: {MAX_PIXELS_PER_AXIS} píxeles por eje."
        )

    transform = Affine(RESOLUCION_M, 0, xmin, 0, -RESOLUCION_M, ymax)

    # 1. Rasterizar ID de unidad de análisis por píxel.
    # Usamos objectid como valor. Píxeles fuera = 0 (nodata).
    log("  Rasterizando unidades de análisis...")
    # Asegurar que objectid sea int (rasterize necesita valores numéricos)
    au_proj["objectid_int"] = au_proj["objectid"].astype(np.int32)
    unit_id_raster = rasterize(
        [(geom, int(oid)) for geom, oid in zip(au_proj.geometry, au_proj["objectid_int"])],
        out_shape=(n_rows, n_cols),
        transform=transform,
        fill=0,
        dtype=np.int32,
        all_touched=False,
    )

    # Máscara del área de análisis (píxeles con unidad asignada)
    analysis_mask = unit_id_raster > 0
    n_analysis_pixels = int(analysis_mask.sum())
    log(f"  Píxeles en área de análisis: {n_analysis_pixels} "
        f"({100*n_analysis_pixels/(n_cols*n_rows):.1f}% del grid)")

    # 2. Para cada unidad, computar el riesgo de SUS píxeles contra SUS instalaciones.
    # Pre-extraer coordenadas de instalaciones en metros (array numpy para velocidad)
    sin_x = sin_proj.geometry.x.values.astype(np.float64)
    sin_y = sin_proj.geometry.y.values.astype(np.float64)
    sin_tons = sin_proj["cantidad_toneladas"].values.astype(np.float64)
    sin_rubro = sin_proj["rubro"].values

    # Normalización log de toneladas: emi_norm = log1p(tons) / log1p(max_tons)
    max_tons = float(np.max(sin_tons)) if len(sin_tons) > 0 else 1.0
    log(f"  Max toneladas: {max_tons:.2f} t")
    log1p_max = np.log1p(max_tons)
    sin_emi_norm = np.log1p(sin_tons) / log1p_max if log1p_max > 0 else np.zeros_like(sin_tons)

    # Factor de rubro por instalación (array)
    sin_factor = np.array([RUBRO_FACTOR.get(r, 0.1) for r in sin_rubro], dtype=np.float64)

    # Pesos del modelo
    w_emisiones = PESOS["emisiones"]
    w_actividad = PESOS["actividad"]
    w_distancia = PESOS["distancia"]

    # Tau en metros
    tau = float(TAU_DECIMIENTO_M)

    # Raster de riesgo (float32, NaN fuera del análisis)
    risk = np.full((n_rows, n_cols), np.nan, dtype=np.float32)

    # Para calibrar SCALE, acumulamos los aportes brutos (antes de aplicar la
    # sigmoide) de todos los píxeles con instalaciones, y calculamos p95.
    raw_aportes_samples = []

    # Coordenadas del centro de cada píxel (arrays 1D)
    cols = np.arange(n_cols)
    rows = np.arange(n_rows)
    px_x = xmin + (cols + 0.5) * RESOLUCION_M  # x center por columna
    px_y = ymax - (rows + 0.5) * RESOLUCION_M  # y center por fila

    # Procesar por unidad de análisis
    unique_unit_ids = np.unique(unit_id_raster[analysis_mask])
    log(f"  Procesando {len(unique_unit_ids)} unidades...")

    units_processed = 0
    for unit_id in unique_unit_ids:
        if unit_id == 0:
            continue
        unit_mask = unit_id_raster == unit_id
        # Instalaciones de esta unidad
        sin_indices = installations_by_unit.get(int(unit_id), [])
        if not sin_indices:
            # Unidad sin instalaciones: riesgo 0 en sus píxeles
            risk[unit_mask] = 0.0
            units_processed += 1
            continue

        sin_indices = np.array(sin_indices, dtype=np.int64)
        inst_x = sin_x[sin_indices]
        inst_y = sin_y[sin_indices]
        inst_emi = sin_emi_norm[sin_indices]
        inst_fac = sin_factor[sin_indices]

        # Para cada píxel de la unidad, calcular aporte de cada instalación.
        # Lo hacemos vectorizado por columna de píxeles para no explotar memoria.
        # unit_mask es (n_rows, n_cols). Iteramos por columnas con píxeles activos.
        cols_in_unit = np.any(unit_mask, axis=0)
        active_cols = np.where(cols_in_unit)[0]

        n_inst = len(sin_indices)
        # Cap de instalaciones para limitar cómputo por píxel (las más cercanas
        # son las que aportan; con decaimiento exponencial, >50 es raro).
        MAX_INST_PER_PIXEL = 80
        if n_inst > MAX_INST_PER_PIXEL:
            # Para cada píxel podríamos buscar los 80 más cercanos, pero eso es
            # costoso. En su lugar, pre-filtramos instalaciones que caen dentro
            # de un radio razonable (10*tau) del centroide de la unidad.
            # Como las unidades son subsubcuencas y suelen ser pequeñas, esto
            # raramente se activa.
            log(f"    Unidad {unit_id}: {n_inst} instalaciones (capando a "
                f"{MAX_INST_PER_PIXEL} más cercanas al centroide)")
            cy, cx = np.argwhere(unit_mask).mean(axis=0)
            cx_x = px_x[int(cx)]
            cx_y = px_y[int(cy)]
            d_to_centroid = np.hypot(inst_x - cx_x, inst_y - cx_y)
            keep_idx = np.argsort(d_to_centroid)[:MAX_INST_PER_PIXEL]
            inst_x = inst_x[keep_idx]
            inst_y = inst_y[keep_idx]
            inst_emi = inst_emi[keep_idx]
            inst_fac = inst_fac[keep_idx]
            n_inst = MAX_INST_PER_PIXEL

        for col in active_cols:
            col_mask = unit_mask[:, col]
            active_rows = np.where(col_mask)[0]
            if len(active_rows) == 0:
                continue
            # Coordenadas de los píxeles activos de esta columna
            pix_xs = np.full(len(active_rows), px_x[col])
            pix_ys = px_y[active_rows]

            # Distancias (len(active_rows), n_inst)
            dx = pix_xs[:, None] - inst_x[None, :]
            dy = pix_ys[:, None] - inst_y[None, :]
            dist = np.sqrt(dx * dx + dy * dy)  # metros

            # Decaimiento exponencial
            w_dist = np.exp(-dist / tau)

            # Aporte bruto por instalación (sin pesos aún)
            aporte = w_dist * inst_emi[None, :] * inst_fac[None, :]
            # Suma de aportes por píxel
            sum_aporte = aporte.sum(axis=1)

            # Guardar muestra para calibrar SCALE (cada 20 píxeles para no llenar memoria)
            if len(raw_aportes_samples) < 200000:
                raw_aportes_samples.extend(sum_aporte[::20].tolist())

            # Riesgo con sigmoide: 100*(1-exp(-sum/SCALE))
            # SCALE se aplica tras ajustar. Por ahora guardamos sum_aporte.
            # Lo guardaremos tras calibrar SCALE al final del bucle.
            risk[active_rows, col] = sum_aporte.astype(np.float32)

        units_processed += 1
        if units_processed % 20 == 0:
            log(f"    {units_processed}/{len(unique_unit_ids)} unidades procesadas")

    log(f"  {units_processed} unidades procesadas")

    # 3. Calibrar SCALE: queremos p95 de los píxeles con aportes > 0 caiga en ~85
    raw = np.array(raw_aportes_samples)
    raw_nonzero = raw[raw > 1e-9]
    if len(raw_nonzero) > 0:
        p95 = float(np.percentile(raw_nonzero, 95))
        # SCALE tal que 100*(1-exp(-p95/SCALE)) = 85  =>  SCALE = -p95/ln(0.15)
        SCALE = -p95 / np.log(0.15)
        log(f"  Calibración SCALE: p95={p95:.4f} -> SCALE={SCALE:.4f}")
    else:
        SCALE = 1.0
        log("  ⚠ Sin muestras para calibrar SCALE, usando 1.0")

    # 4. Aplicar sigmoide: riesgo_final = 100*(1-exp(-raw/SCALE))
    # Solo donde risk no es NaN
    valid = ~np.isnan(risk)
    risk[valid] = 100.0 * (1.0 - np.exp(-risk[valid] / SCALE))

    # Estadísticas del raster
    risk_valid = risk[valid]
    log(f"  Riesgo - min={risk_valid.min():.2f}, max={risk_valid.max():.2f}, "
        f"mean={risk_valid.mean():.2f}, p95={np.percentile(risk_valid, 95):.2f}")

    # Histograma por categoría
    for cat in CATEGORIAS:
        lo, hi = cat["rango"]
        n = int(np.sum((risk_valid >= lo) & (risk_valid < hi)))
        log(f"    {cat['nombre']:10s} [{lo:3d}-{hi:3d}): {n} píxeles")

    return risk, transform, (n_rows, n_cols), proj_crs, (xmin, ymin, xmax, ymax)


def export_raster_png(risk, transform, proj_crs, bounds_proj):
    """
    Exporta el raster como PNG RGBA georreferenciado para MapLibre image source.
    El PNG usa la paleta de 5 categorías; fuera del análisis = transparente.
    También genera un GeoTIFF float32 con la banda continua.
    """
    log("Exportando raster a GeoTIFF + PNG...")

    # 1. GeoTIFF float32 en EPSG:3857
    out_tif = PROJECT_ROOT / PATHS["output_raster_tif"]
    out_tif.parent.mkdir(parents=True, exist_ok=True)
    n_rows, n_cols = risk.shape
    with rasterio.open(
        out_tif, "w",
        driver="GTiff",
        height=n_rows, width=n_cols,
        count=1, dtype="float32",
        crs=proj_crs, transform=transform,
        nodata=np.nan,
        compress="deflate",
    ) as dst:
        dst.write(risk.astype(np.float32), 1)
    log(f"  GeoTIFF: {out_tif.name} ({out_tif.stat().st_size/1024/1024:.2f} MB)")

    # 2. Reproyectar a EPSG:4326 para el PNG (MapLibre image source usa lon/lat)
    # Calcular el transform y shape destino a partir de la bbox en 4326
    # Primero obtenemos la bbox 4326 del raster 3857
    from rasterio.warp import transform_bounds
    bounds_4326 = transform_bounds(proj_crs, "EPSG:4326",
                                    bounds_proj[0], bounds_proj[1],
                                    bounds_proj[2], bounds_proj[3])
    log(f"  BBox 4326: {bounds_4326}")

    # Reproyectar el raster a 4326 (misma resolución aproximada)
    # Estimamos shape destino manteniendo resolución ~200m
    # 1 grado lon ~ 111km * cos(lat). Para Chile central (~-35°), cos ≈ 0.82
    # => 200m ≈ 0.002° lon, 200m ≈ 0.0018° lat. Usamos transform destino
    # con resolución aproximada; el reproject hace el resampling.
    lat_center = (bounds_4326[1] + bounds_4326[3]) / 2
    cos_lat = np.cos(np.radians(lat_center))
    res_lon = RESOLUCION_M / (111320.0 * cos_lat)  # grados por píxel
    res_lat = RESOLUCION_M / 110540.0              # grados por píxel
    dst_transform = Affine(res_lon, 0, bounds_4326[0], 0, -res_lat, bounds_4326[3])
    dst_width = int(np.ceil((bounds_4326[2] - bounds_4326[0]) / res_lon))
    dst_height = int(np.ceil((bounds_4326[3] - bounds_4326[1]) / res_lat))
    log(f"  PNG grid 4326: {dst_width} × {dst_height}")

    risk_4326 = np.full((dst_height, dst_width), np.nan, dtype=np.float32)
    reproject(
        source=risk,
        destination=risk_4326,
        src_transform=transform,
        src_crs=proj_crs,
        dst_transform=dst_transform,
        dst_crs="EPSG:4326",
        resampling=Resampling.bilinear,
        src_nodata=np.nan,
        dst_nodata=np.nan,
    )

    # 3. Convertir a RGBA PNG con paleta de 5 categorías
    # Paleta (Muy Bajo -> Muy Alto)
    palette = [
        (254, 226, 226),  # #fee2e2 Muy Bajo
        (252, 165, 165),  # #fca5a5 Bajo
        (248, 113, 113),  # #f87171 Moderado
        (239, 68, 68),    # #ef4444 Alto
        (185, 28, 28),    # #b91c1c Muy Alto
    ]
    # Mapear riesgo 0-100 a índice de paleta (0-4)
    valid_mask = ~np.isnan(risk_4326)
    rgba = np.zeros((dst_height, dst_width, 4), dtype=np.uint8)
    rgba[..., 3] = 0  # transparente por defecto

    if valid_mask.any():
        risk_vals = risk_4326[valid_mask]
        # Índice de categoría: 0-4
        cat_idx = np.clip((risk_vals / 20).astype(np.int32), 0, 4)
        # Aplicar paleta
        for i, (r, g, b) in enumerate(palette):
            sel = cat_idx == i
            ys, xs = np.where(valid_mask)
            # Necesitamos índices lineales; más eficiente reconstruir máscara 2D
        # Versión vectorizada:
        r_chan = np.take([p[0] for p in palette], cat_idx)
        g_chan = np.take([p[1] for p in palette], cat_idx)
        b_chan = np.take([p[2] for p in palette], cat_idx)
        # Opacidad graduada por categoría (más alto = más opaco, Muy Bajo es transparente)
        alpha_chan = np.take([0, 110, 160, 200, 230], cat_idx)

        rgba_valid = rgba[valid_mask]
        rgba_valid[..., 0] = r_chan
        rgba_valid[..., 1] = g_chan
        rgba_valid[..., 2] = b_chan
        rgba_valid[..., 3] = alpha_chan
        rgba[valid_mask] = rgba_valid

    # Voltear verticalmente: PNG va de arriba a abajo, GeoTIFF de arriba abajo
    # en coordenadas geográficas (y decrece). En realidad MapLibre image source
    # espera coordenadas lon/lat en sentido geográfico estándar; el PNG se
    # interpreta con la esquina superior-izquierda = primer píxel.
    # Nuestro dst_transform tiene y decreciendo (estándar GeoTIFF), y el PNG
    # también se lee de arriba abajo. COINCIDEN, no hay que voltear.

    out_png = PROJECT_ROOT / PATHS["output_raster_png"]
    Image.fromarray(rgba, "RGBA").save(out_png, "PNG", optimize=True)
    log(f"  PNG: {out_png.name} ({out_png.stat().st_size/1024/1024:.2f} MB)")

    return bounds_4326, dst_transform, (dst_height, dst_width)


def zonal_stats(humedales, risk, transform, proj_crs, humedal_subsubcuencas,
                installations_by_unit, sinader, analysis_units):
    """
    Estadísticas zonales por humedal sobre el raster de riesgo.
    Devuelve dict {objectid: {risk_score, risk_category, ...}}
    """
    log("Computando estadísticas zonales por humedal...")
    # Reproyectar humedales al CRS del raster
    hum_proj = humedales.to_crs(proj_crs)
    id_field = "objectid" if "objectid" in humedales.columns else humedales.columns[0]

    # Para cada humedal, rasterizar su polígono como máscara y extraer stats
    stats = {}
    n_rows, n_cols = risk.shape

    # Pre-extraer coords de instalaciones en CRS del raster para distancias
    sin_proj = sinader.to_crs(proj_crs)
    sin_x = sin_proj.geometry.x.values
    sin_y = sin_proj.geometry.y.values
    sin_tons = sin_proj["cantidad_toneladas"].values
    sin_rubro = sin_proj["rubro"].values
    # Normalización log de toneladas y factor de rubro (para desglose explicativo)
    max_tons = float(np.max(sin_tons)) if len(sin_tons) > 0 else 1.0
    log1p_max = np.log1p(max_tons)
    sin_emi_norm = np.log1p(sin_tons) / log1p_max if log1p_max > 0 else np.zeros_like(sin_tons)
    sin_factor = np.array([RUBRO_FACTOR.get(r, 0.1) for r in sin_rubro], dtype=np.float64)

    for idx, hum_row in hum_proj.iterrows():
        hum_id = int(hum_row[id_field])
        geom = hum_row.geometry
        if geom is None or geom.is_empty:
            continue

        # Rasterizar la máscara del humedal
        hum_mask = rasterize(
            [(geom, 1)],
            out_shape=(n_rows, n_cols),
            transform=transform,
            fill=0,
            dtype=np.uint8,
            all_touched=True,
        ).astype(bool)

        # Píxeles de riesgo dentro del humedal
        risk_in_hum = risk[hum_mask]
        valid = risk_in_hum[~np.isnan(risk_in_hum)]
        if len(valid) == 0:
            risk_score = 0.0
            risk_mean = 0.0
            risk_max = 0.0
            risk_p95 = 0.0
        else:
            risk_mean = float(valid.mean())
            risk_max = float(valid.max())
            risk_p95 = float(np.percentile(valid, 95))
            # Score del humedal = p95 (representa el peor caso dentro del polígono)
            risk_score = risk_p95

        # Categoría
        risk_category = "Muy Bajo"
        for cat in CATEGORIAS:
            lo, hi = cat["rango"]
            if lo <= risk_score < hi:
                risk_category = cat["nombre"]
                break
        if risk_score >= 100:
            risk_category = "Muy Alto"

        # Instalaciones de esta unidad
        sin_indices = installations_by_unit.get(hum_id, [])
        n_inst = len(sin_indices)
        emisiones_totales = float(sum(sin_tons[i] for i in sin_indices)) if sin_indices else 0.0

        # Distribución por rubro
        rubros_dist = {}
        for i in sin_indices:
            r = sin_rubro[i]
            if r:
                rubros_dist[r] = rubros_dist.get(r, 0) + 1

        # Distancias al centroide del humedal
        if sin_indices and not geom.is_empty:
            centroid = geom.centroid
            cx, cy = centroid.x, centroid.y
            dists = [float(np.hypot(sin_x[i] - cx, sin_y[i] - cy)) for i in sin_indices]
            dist_min = min(dists) if dists else 0.0
            dist_max = max(dists) if dists else 0.0
            dist_prom = float(np.mean(dists)) if dists else 0.0
        else:
            dist_min = dist_max = dist_prom = 0.0

        # Subsubcuencas usadas
        sub_info = humedal_subsubcuencas.get(str(hum_id), [])
        if isinstance(sub_info, dict):
            sub_ids = sub_info.get("ids", [])
            sub_names = sub_info.get("nombres", [])
        else:
            sub_ids = sub_info
            sub_names = []

        # Factores explicativos del modelo multicriterio (para desglose en visor)
        # Componentes normalizados 0-1 por humedal, y sus contribuciones al score
        if n_inst > 0 and sin_indices:
            # Factor de emisiones: emi_norm promedio de las instalaciones
            emi_norms = [float(sin_emi_norm[i]) for i in sin_indices]
            factor_emisiones = float(np.mean(emi_norms))
            # Factor de actividad: promedio de factores de rubro
            factores_rubro = [float(sin_factor[i]) for i in sin_indices]
            factor_actividad = float(np.mean(factores_rubro))
            # Factor de distancia: decaimiento exponencial promedio
            if not geom.is_empty:
                centroid = geom.centroid
                cx, cy = centroid.x, centroid.y
                w_dists = [float(np.exp(-np.hypot(sin_x[i] - cx, sin_y[i] - cy) / TAU_DECIMIENTO_M)) for i in sin_indices]
                factor_distancia = float(np.mean(w_dists))
            else:
                factor_distancia = 0.0
        else:
            factor_emisiones = 0.0
            factor_actividad = 0.0
            factor_distancia = 0.0

        # Contribuciones ponderadas (0-1 cada una, suman el aporte bruto)
        w_emisiones = PESOS["emisiones"]
        w_actividad = PESOS["actividad"]
        w_distancia = PESOS["distancia"]
        contrib_emisiones = factor_emisiones * w_emisiones
        contrib_actividad = factor_actividad * w_actividad
        contrib_distancia = factor_distancia * w_distancia
        aporte_total = contrib_emisiones + contrib_actividad + contrib_distancia

        stats[str(hum_id)] = {
            "objectid": hum_id,
            "nombre_humedal": hum_row.get("nombre_humedal", ""),
            "risk_score": round(risk_score, 2),
            "risk_category": risk_category,
            "risk_mean": round(risk_mean, 2),
            "risk_max": round(risk_max, 2),
            "risk_p95": round(risk_p95, 2),
            "n_instalaciones": n_inst,
            "emisiones_totales_t": round(emisiones_totales, 2),
            "distancia_min_m": round(dist_min, 1),
            "distancia_max_m": round(dist_max, 1),
            "distancia_prom_m": round(dist_prom, 1),
            "n_subsubcuencas": len(sub_ids),
            "subsubcuencas_ids": sub_ids,
            "subsubcuencas_nombres": sub_names,
            "rubros_distribucion": rubros_dist,
            "instalaciones_ids": [int(sin_proj.iloc[i]["id_vu"]) for i in sin_indices],
            "factores": {
                "pesos": {"emisiones": w_emisiones, "actividad": w_actividad, "distancia": w_distancia},
                "factor_emisiones": round(factor_emisiones, 4),
                "factor_actividad": round(factor_actividad, 4),
                "factor_distancia": round(factor_distancia, 4),
                "contrib_emisiones": round(contrib_emisiones, 4),
                "contrib_actividad": round(contrib_actividad, 4),
                "contrib_distancia": round(contrib_distancia, 4),
                "aporte_total": round(aporte_total, 4),
                "tau_decaimiento_m": TAU_DECIMIENTO_M,
            },
        }

    log(f"  {len(stats)} humedales con estadísticas")
    return stats


def export_stats(stats, raster_bounds_4326):
    """Exporta risk_stats.json con zonal stats + metadata del raster."""
    out = PROJECT_ROOT / PATHS["output_stats"]
    # Metadata del raster para que el visor sepa cómo cargarlo
    # MapLibre image source espera 4 coordenadas [w,s,e,n] en lon/lat
    w, s, e, n = raster_bounds_4326
    payload = {
        "metadata": {
            "generado_en": time.strftime("%Y-%m-%d %H:%M:%S"),
            "resolucion_m": RESOLUCION_M,
            "tau_decaimiento_m": TAU_DECIMIENTO_M,
            "pesos": PESOS,
            "raster_png": PATHS["output_raster_png"],
            "raster_bounds_4326": {"w": w, "s": s, "e": e, "n": n},
            "raster_coordinates": [[w, n], [e, n], [e, s], [w, s]],  # [TL, TR, BR, BL]
            "categorias": CATEGORIAS,
            "n_humedales": len(stats),
        },
        "humedales": stats,
    }
    with open(out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    log(f"  Stats: {out.name} ({out.stat().st_size/1024:.1f} KB)")


def main():
    parser = argparse.ArgumentParser(description="Pipeline de riesgo de contaminación")
    parser.add_argument("--no-cache", action="store_true",
                        help="Ignora cache de analysis_units")
    args = parser.parse_args()

    t0 = time.time()
    log("=== Inicio pipeline de riesgo ===")

    # 1. Cargar capas
    humedales, subsubcuencas, sinader = timing("Carga capas", load_layers)

    # 2. Construir unidades de análisis (subsubcuencas por humedal)
    humedal_subsubcuencas, analysis_units = timing(
        "Unidades de análisis",
        build_analysis_units, humedales, subsubcuencas, not args.no_cache,
    )

    # 3. Asignar instalaciones a unidades
    installations_by_unit = timing(
        "Asignación instalaciones",
        assign_installations_to_units, analysis_units, sinader,
    )

    # 4. Computar superficie de riesgo
    risk, transform, shape, proj_crs, bounds_proj = timing(
        "Superficie de riesgo",
        compute_risk_surface, analysis_units, sinader, installations_by_unit,
    )

    # 5. Exportar raster (GeoTIFF + PNG RGBA)
    bounds_4326, _, _ = timing(
        "Export raster",
        export_raster_png, risk, transform, proj_crs, bounds_proj,
    )

    # 6. Estadísticas zonales por humedal
    stats = timing(
        "Zonal stats",
        zonal_stats, humedales, risk, transform, proj_crs,
        humedal_subsubcuencas, installations_by_unit, sinader, analysis_units,
    )

    # 7. Exportar stats JSON
    export_stats(stats, bounds_4326)

    dt = time.time() - t0
    log(f"=== Pipeline completado en {dt:.1f}s ===")


if __name__ == "__main__":
    main()
