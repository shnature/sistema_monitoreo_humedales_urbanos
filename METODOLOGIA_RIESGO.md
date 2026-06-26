# Metodología de Análisis de Riesgo de Contaminación de Humedales

Este documento describe la metodología aplicada para la evaluación espacial del riesgo de contaminación de humedales urbanos en Chile en el marco del proyecto **GEOAI**. El modelo abandona el uso de buffers estáticos (delimitaciones circulares) y adopta un enfoque continuo de análisis espacial multicriterio basado en procesamiento raster y cuencas hidrográficas.

---

## 1. Definición del Área de Influencia

El área de influencia y estudio para cada humedal no está determinada por límites artificiales circulares (e.g. buffers de 2 km), sino por la **conectividad hidrológica de la cuenca**.

1.  **Unidad de Análisis**: Para cada humedal, se identifican las subsubcuencas hidrográficas (según la delimitación de la Dirección General de Aguas - DGA) que lo intersectan total o parcialmente. La unión de estas subsubcuencas hidrográficas constituye la unidad de análisis de influencia territorial.
2.  **Instalaciones Consideradas**: Únicamente se incorporan en la evaluación las instalaciones del Sistema Nacional de Declaración de Residuos (**SINADER**) ubicadas dentro de la unidad de análisis de cada humedal.

---

## 2. Variables y Criterios del Modelo

El modelo continuo de riesgo combina tres variables clave a nivel espacial:

### A. Componente de Distancia (Decaimiento Exponencial)
El potencial de impacto disminuye a medida que aumenta la distancia física de la instalación respecto del receptor. Esto se modela mediante una función de decaimiento exponencial:

$$W(d) = e^{-\frac{d}{\tau}}$$

Donde:
*   $d$ es la distancia euclidiana en metros.
*   $\tau$ es el factor de decaimiento, establecido en **$1000$ metros**. A $100$ m el aporte de riesgo es de $\sim 90\%$, a $1000$ m es de $\sim 37\%$, y a $5000$ m decae a $\sim 0.7\%$.

### B. Componente de Emisiones (Normalización Logarítmica)
El riesgo aumenta con el volumen de emisiones anuales declaradas. Para mitigar el sesgo provocado por valores extremos y outliers, se aplica una transformación y normalización logarítmica:

$$E_k = \frac{\ln(1 + T_k)}{\ln(1 + T_{\max})}$$

Donde:
*   $T_k$ representa las toneladas anuales emitidas por la instalación $k$.
*   $T_{\max}$ representa el volumen de emisión máximo registrado en todo el dataset de instalaciones ($\sim 9.096$ puntos).
*   $E_k \in [0, 1]$.

### C. Componente de Actividad Económica (Factor de Rubro)
Se asigna un factor de vulnerabilidad/peligrosidad $F_k \in [0.1, 1.0]$ al rubro económico de la instalación $k$ (19 rubros en total), clasificados en 5 niveles:

| Factor | Categoría | Rubros Asociados |
| :--- | :--- | :--- |
| **1.0** | Alto | Industria química/plástico/caucho, Refinería, Gestores de residuos, Termoeléctricas, Papel/celulosa, Minería. |
| **0.8** | Medio-Alto | Agropecuaria, Pesca/acuicultura, Plantas de tratamiento de aguas servidas, Cemento/cal/yeso, Madera/silvicultura. |
| **0.6** | Medio | Otras manufactureras, Construcción, Captación/tratamiento/distribución de agua, Otras centrales eléctricas. |
| **0.3** | Bajo | Comercio mayorista, Comercio minorista, Ventas y mantención de vehículos. |
| **0.1** | Muy Bajo | Otras actividades. |

---

## 3. Formulación Matemática del Modelo de Riesgo

El cálculo de la superficie continua de riesgo se realiza a nivel de píxel con una resolución espacial de **$200$ metros por píxel**.

### Ecuación 1: Aporte Acumulado por Píxel
Para cualquier píxel $(x, y)$ situado en el espacio de estudio, el aporte total de riesgo es la sumatoria de las influencias de las instalaciones $k$ del SINADER asociadas a su unidad de análisis ($I$):

$$\text{Aporte\_total}(x, y) = \sum_{k \in I} W(d_k(x, y)) \cdot E_k \cdot F_k$$

Donde:
*   $d_k(x, y)$ es la distancia euclidiana en metros entre el píxel $(x, y)$ y la coordenada geográfica de la instalación $k$.
*   $E_k$ es la emisión log-normalizada de la instalación $k$.
*   $F_k$ es el factor de rubro de la instalación $k$.

### Ecuación 2: Ecuación Final del Riesgo Continuo (Saturación Suave)
El score continuo de riesgo se calcula aplicando una sigmoide de saturación suave (función exponencial negativa) para acotar el valor final en una escala comprensible de $0$ a $100$:

$$\text{Riesgo}(x, y) = 100 \cdot \left( 1 - e^{-\frac{\text{Aporte\_total}(x, y)}{\text{SCALE}}} \right)$$

Donde:
*   $\text{SCALE}$ es una constante de calibración automática. El pipeline calcula el percentil 95 ($P_{95}$) de la distribución de todos los aportes brutos en píxeles válidos con presencia de instalaciones, y calibra la escala para que ese percentil corresponda a un valor de riesgo de $85$:

$$\text{SCALE} = -\frac{P_{95}}{\ln(0.15)}$$

---

## 4. Estadísticas Zonales por Humedal (Score Final)

Para resumir la superficie continua de riesgo en métricas discretas para cada humedal, el visor lee las estadísticas zonales calculadas por el pipeline de Python sobre el polígono del humedal:

1.  **Score del Humedal ($S_H$)**: Se extrae el **percentil 95** del raster continuo de riesgo dentro del contorno del polígono del humedal. Esto representa el peor escenario de riesgo al que se expone el humedal en su superficie.
2.  **Categorización del Riesgo**: El score final se agrupa en cinco rangos visuales:
    *   **Muy Bajo**: $0 \le S_H < 20$ (color `#fee2e2`)
    *   **Bajo**: $20 \le S_H < 40$ (color `#fca5a5`)
    *   **Moderado**: $40 \le S_H < 60$ (color `#f87171`)
    *   **Alto**: $60 \le S_H < 80$ (color `#ef4444`)
    *   **Muy Alto**: $80 \le S_H \le 100$ (color `#b91c1c`)

3.  **Factores Promedio Explicativos**: Para dar transparencia a la contribución de las variables en el panel de desglose del visor, se calculan los factores promedio de las instalaciones de su unidad de análisis ($I$):
    *   **Factor Emisiones Promedio** ($\overline{F_{emi}}$): $\frac{1}{|I|}\sum_{i \in I} E_i$
    *   **Factor Actividad Promedio** ($\overline{F_{act}}$): $\frac{1}{|I|}\sum_{i \in I} F_i$
    *   **Factor Distancia Promedio** ($\overline{F_{dist}}$): $\frac{1}{|I|}\sum_{i \in I} e^{-dist(i, C_H)/\tau}$ (donde $C_H$ es el centroide del humedal).
    *   **Aporte Detallado**: El aporte pre-SCALE explicativo para el desglose del humedal se calcula ponderando los promedios según la propuesta original (50% emisiones, 30% actividad, 20% distancia):

$$\text{Aporte\_explicativo} = (0.5 \cdot \overline{F_{emi}}) + (0.3 \cdot \overline{F_{act}}) + (0.2 \cdot \overline{F_{dist}})$$
