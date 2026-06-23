# Actualización del Modelo de Riesgo de Contaminación

La implementación debe abandonar el enfoque actual basado en operaciones geométricas entre polígonos y puntos (intersecciones, buffers y conteos espaciales) y reemplazarlo por un enfoque basado en procesamiento raster.

El objetivo es generar una superficie continua de riesgo de contaminación, evitando discontinuidades espaciales y permitiendo análisis más eficientes y escalables.

La metodología deberá seguir los siguientes pasos:

1. Definir una resolución espacial de trabajo para el análisis (por ejemplo, 30 m por píxel).
2. Rasterizar todas las capas necesarias para el cálculo:

   * Humedales.
   * Subsubcuencas hidrográficas.
   * Instalaciones SINADER.
   * Variables derivadas del análisis de emisiones y actividad económica.
3. Generar superficies raster continuas para cada componente del riesgo.
4. Realizar todas las operaciones de distancia, ponderación, normalización y combinación mediante álgebra de mapas.
5. Calcular el índice final de riesgo como una superficie raster continua con valores entre 0 y 100.
6. Para cada humedal, obtener el valor final mediante estadísticas zonales sobre los píxeles contenidos dentro de su polígono.

Implementa los siguientes cambios en la metodología de cálculo y visualización del riesgo de contaminación asociado a humedales.

## 1. Incorporación de la capa de Subsubcuencas

1. Cargar automáticamente la capa **"SubSubCuencas_Chile.geojson"** al iniciar la aplicación.
2. Incorporar una opción para mostrar u ocultar esta capa.
3. La capa debe visualizarse:

   * Sin relleno.
   * Con bordes suaves y de baja intensidad visual.
   * Sin interferir con la visualización de las demás capas temáticas.

## 2. Nueva definición del área de influencia

Eliminar completamente la metodología basada en buffers de 2 km.

A partir de esta actualización, el área de análisis de cada humedal estará definida por todas las **subsubcuencas hidrográficas que intersecten total o parcialmente dicho humedal**.

Para cada humedal:

1. Identificar todas las subsubcuencas intersectadas.
2. Generar una unidad de análisis compuesta por la unión espacial de esas subsubcuencas.
3. Considerar únicamente las instalaciones registradas en SINADER ubicadas dentro de esa unidad de análisis.
4. Ignorar cualquier instalación SINADER ubicada fuera de dichas subsubcuencas, independientemente de su proximidad al humedal.

## 3. Nuevo modelo de riesgo de contaminación

El riesgo ya no debe calcularse mediante conteo simple de industrias cercanas.

En su lugar, implementar un modelo continuo de riesgo basado en análisis multicriterio espacial.

### 3.1 Componente de distancia

Implementar una función de decaimiento por distancia (*Distance Decay*).

El aporte de una instalación al riesgo debe disminuir progresivamente a medida que aumenta su distancia respecto del humedal.

Considerar una función de decaimiento exponencial, gaussiana o Kernel Density.

El comportamiento esperado es:

* Una instalación ubicada a 100 metros debe aportar significativamente más riesgo que una ubicada a 1 km.
* Una instalación ubicada a 1 km debe aportar significativamente más riesgo que una ubicada a 5 km.
* No deben existir umbrales binarios de inclusión/exclusión asociados a la distancia.

### 3.2 Componente de emisiones

Incorporar la cantidad de residuos emitidos por cada instalación SINADER.

El aporte al riesgo debe aumentar proporcionalmente al volumen de emisiones reportadas.

Para evitar sesgos producidos por valores extremos, aplicar una normalización adecuada antes de incorporar esta variable al modelo.

### 3.3 Componente de actividad económica

Asignar a cada instalación un factor de riesgo asociado a su potencial de generación de impactos sobre cuerpos de agua superficiales y ecosistemas acuáticos.

Propuesta inicial de clasificación:

### Riesgo Alto (factor sugerido = 1.0)

Actividades con alta probabilidad de generar contaminantes persistentes, tóxicos o de difícil remediación:

* Industria química, de plástico y caucho.
* Refinería de petróleo.
* Gestores de residuos.
* Termoeléctricas.
* Industria del papel y celulosa.
* Minería.

### Riesgo Medio-Alto (factor sugerido = 0.8)

Actividades con potencial significativo de contaminación por nutrientes, sedimentos, materia orgánica o sustancias químicas:

* Producción agropecuaria.
* Pesca y acuicultura.
* Plantas de tratamiento de aguas servidas.
* Producción de cemento, cal y yeso.
* Industria de la madera y silvicultura.

### Riesgo Medio (factor sugerido = 0.6)

Actividades con impactos potenciales indirectos o moderados:

* Otras industrias manufactureras.
* Construcción.
* Captación, tratamiento y distribución de agua.
* Otras centrales de generación eléctrica.

### Riesgo Bajo (factor sugerido = 0.3)

Actividades con bajo potencial de contaminación hídrica directa:

* Comercio mayorista.
* Comercio minorista.
* Ventas y mantención de vehículos automotores.

### Riesgo Muy Bajo (factor sugerido = 0.1)

Actividades cuya relación con la contaminación hídrica es generalmente indirecta o marginal:

* Otras actividades.

Asignar un factor de ponderación a cada categoría para incorporarlo al cálculo final del riesgo.

## 4. Cálculo multicriterio del riesgo

Calcular el riesgo de contaminación mediante una combinación ponderada de variables normalizadas.

Propuesta inicial de ponderaciones:

| Variable                    | Peso |
| --------------------------- | ---- |
| Cantidad de emisiones       | 50%  |
| Tipo de actividad económica | 30%  |
| Distancia al humedal        | 20%  |

La implementación debe permitir modificar estas ponderaciones en el futuro sin necesidad de reestructurar el modelo.

## 5. Índice final de riesgo

Generar un índice continuo de riesgo de contaminación en una escala de 0 a 100.

El índice debe:

* Considerar simultáneamente distancia, emisiones y tipo de actividad.
* Saturar en 100 cuando se alcancen niveles extremos de riesgo.
* Evitar clasificaciones binarias o discontinuidades espaciales.
* Mantener una transición gradual entre zonas de bajo y alto riesgo.

## 6. Clasificación visual

A partir del índice continuo (0–100), generar las siguientes categorías:

| Categoría | Rango  |
| --------- | ------ |
| Muy Bajo  | 0–20   |
| Bajo      | 20–40  |
| Moderado  | 40–60  |
| Alto      | 60–80  |
| Muy Alto  | 80–100 |

Representar estas categorías mediante una escala de colores que vaya desde tonos claros hasta tonos rojos intensos.

## 7. Información mostrada al usuario

Al seleccionar un humedal, mostrar:

* Riesgo de contaminación (0–100).
* Categoría de riesgo.
* Número de instalaciones SINADER consideradas.
* Emisiones totales acumuladas.
* Distribución de instalaciones por categoría de actividad económica.
* Distancia mínima, máxima y promedio entre las instalaciones consideradas y el humedal.
* Subsubcuencas utilizadas en el análisis.
