# Evolución de las líneas de investigación en Web Science (2012–2026)

Replicación y actualización empírica del **Diagrama Mariposa (*Web Science Butterfly Heat Map*)** propuesto originalmente por Hooper, Marie y Kalampokis (2012) en *Dissecting the Butterfly: Representation of Disciplines Publishing at the Web Science Conference Series*, aplicada a las ediciones **ACM WebSci 2025** y **ACM WebSci 2026**.

## 1. Objetivo del proyecto

Analizar cómo han evolucionado las disciplinas que publican en Web Science en los últimos 14 años, contrastando la fotografía empírica de 2009–2011 con el panorama actual (2025–2026) y corrigiendo las principales limitaciones metodológicas reconocidas en el artículo original:

* **Sin sesgo hacia Informática:** Se sustituye la extracción basada en la taxonomía ACM (Saffron) por un **vocabulario controlado híbrido** (15 tópicos normalizados mediante expresiones regulares) basado en la *Web Science Subject Categorization* (WSSC) y en el corpus real.
* **Mapeo cuantitativo reproducible:** En lugar de la clasificación manual y subjetiva de 2012, cada disciplina se puntúa combinando volumen y centralidad estructural:
  $$\text{Score}(\text{disciplina}) = \sum \text{Frecuencia} + 10 \cdot \sum \text{Betweenness Centrality}$$
* **Topología actualizada:** Se incorpora el nodo **Politics & Governance**, cuya ausencia fue señalada como brecha en 2012.

## 2. Datos y progresión iterativa (3 versiones)

A partir de los registros bibliográficos oficiales de DBLP (`.bib`) de **WebSci 2025** (DOI: `10.1145/3717867`) y **WebSci 2026** (DOI: `10.1145/3795766`), el experimento evolucionó en tres fases para resolver las restricciones de acceso (*paywall* de ACM):


| Versión | Datos utilizados | Regla y umbrales | Ventaja principal | Limitación clave |
| :--- | :--- | :--- | :--- | :--- |
| **1. WebSci 2026** | Edición 2026 | `min_hits=1` · Verde $\ge 5.0$, Amarillo $\ge 1.0$ | Fotografía rápida de la última edición | Ventana corta; sobre-representa el bloque técnico |
| **2. Full-text 2025–2026** | PDFs en abierto vía OpenAlex (sin `REFERENCES`) | `min_hits=3` · Verde $\ge 25.0$, Amarillo $\ge 5.0$ | Máxima profundidad léxica por artículo | Sesgo *Open Access* (deja fuera artículos de pago) |
| **3. Títulos 2025–2026 (Final)** | **100 % de los títulos** de ambos `.bib` | `min_hits=1` · Verde $\ge 15.0$, Amarillo $\ge 3.0$ | Cobertura total del corpus sin sesgo de acceso | Menor densidad de términos por documento |

## 3. Resultados principales

### Mapa final (100 % de los títulos, WebSci 2025–2026)
![Web Science Butterfly Heat Map 2025-2026](mariposa_titulos_2025_2026.png)

### Contraste 2012 vs. 2025–2026
* **Foco técnico:** Migra de la *Web Semántica* (RDF, LOD) y *social tagging* hacia **LLMs, IA generativa, modelos multimodales y auditoría de sesgos**.
* **Foco social:** Pasa de redes sociales tempranas a **desinformación, polarización, toxicidad y moderación multiplataforma**.
* **Cierre de brechas:** **Derecho** y **Economía** pasan de ausentes (rojo) a moderados (amarillo); **Medios**, **Socio-cultural** y **Politics & Governance** se consolidan en verde.
* **Brechas persistentes:** **Biología** y **Ecología** continúan sin representación disciplinar propia (rojo).

## 4. Cómo reproducir el análisis

### Requisitos
```bash
pip install pandas networkx matplotlib requests pypdf