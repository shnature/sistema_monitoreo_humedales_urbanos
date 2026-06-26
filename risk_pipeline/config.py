# Configuración del Modelo de Riesgo de Contaminación
# Modificar aquí los parámetros sin reestructurar el pipeline.

# Resolución del raster en metros por píxel
RESOLUCION_M = 600

# Tau de decaimiento exponencial (metros). w(d) = exp(-d/tau).
# 1000m: instalación a 100m aporta ~90%, a 1km ~37%, a 2km ~14%, a 5km ~0.7%.
TAU_DECIMIENTO_M = 1000

# Ponderaciones del modelo multicriterio (deben sumar 1.0)
PESOS = {
    "emisiones": 0.5,
    "actividad": 0.3,
    "distancia": 0.2,
}

# Factor de riesgo por rubro de actividad económica (0 a 1).
# Asignado según potencial de contaminación hídrica directa.
RUBRO_FACTOR = {
    # Riesgo Alto (1.0) - contaminantes persistentes/tóxicos
    "Industria química, de plástico y caucho": 1.0,
    "Refinería de petróleo": 1.0,
    "Gestores de residuos": 1.0,
    "Termoeléctricas": 1.0,
    "Industria del papel y celulosa": 1.0,
    "Minería": 1.0,
    # Riesgo Medio-Alto (0.8) - nutrientes/sedimentos/materia orgánica
    "Producción agropecuaria": 0.8,
    "Pesca y acuicultura": 0.8,
    "Plantas de tratamiento de aguas servidas": 0.8,
    "Producción de cemento, cal y yeso": 0.8,
    "Industria de la madera y silvicultura": 0.8,
    # Riesgo Medio (0.6) - impactos indirectos/moderados
    "Otras industrias manufactureras": 0.6,
    "Construcción": 0.6,
    "Captación, tratamiento y distribución de agua": 0.6,
    "Otras centrales de generación eléctrica": 0.6,
    # Riesgo Bajo (0.3) - baja contaminación hídrica directa
    "Comercio mayorista": 0.3,
    "Comercio minorista": 0.3,
    "Ventas y mantención de vehículos automotores": 0.3,
    # Riesgo Muy Bajo (0.1) - relación marginal
    "Otras actividades": 0.1,
}

# Categorías de riesgo para clasificación visual (compartidas con el visor)
CATEGORIAS = [
    {"nombre": "Muy Bajo", "rango": [0, 20],   "fill": "#fee2e2", "border": "#fca5a5"},
    {"nombre": "Bajo",     "rango": [20, 40],  "fill": "#fca5a5", "border": "#f87171"},
    {"nombre": "Moderado", "rango": [40, 60],  "fill": "#f87171", "border": "#ef4444"},
    {"nombre": "Alto",     "rango": [60, 80],  "fill": "#ef4444", "border": "#b91c1c"},
    {"nombre": "Muy Alto", "rango": [80, 100], "fill": "#b91c1c", "border": "#7f1d1d"},
]

# Cota máxima de píxeles por eje para evitar rasters gigantes.
# Chile continental es ~5000km de largo: a 200m/px son 25000 píxeles en Y.
# Permitimos hasta 30000; el PNG resultante tiene mucha transparencia (área
# fuera del análisis) y comprime muy bien.
MAX_PIXELS_PER_AXIS = 30000

# Paths (relativos a la raíz del proyecto, no a este archivo)
PATHS = {
    "humedales":  "data/humedales-urbanos.geojson",
    "subsubcuencas": "data/subsubcuencas-chile.geojson",
    "sinader_annual": "data/sinader-2024-annual.geojson",
    "output_raster_tif": "risk_pipeline/output/risk_raster.tif",
    "output_raster_png": "risk_pipeline/output/risk_raster.png",
    "output_stats": "data/risk_stats.json",
    "cache_analysis_units": "risk_pipeline/cache/analysis_units.gpkg",
    "cache_humedal_subsubcuencas": "risk_pipeline/cache/humedal_subsubcuencas.json",
}
