# Memoria Técnica: Análisis Bibliométrico y Mapa Mariposa de Web Science (WebSci 2025–2026)

Este documento describe la arquitectura, el propósito y la evolución de los distintos scripts de Python contenidos en el repositorio. El objetivo general del proyecto es analizar la producción científica de la conferencia **ACM Web Science (WebSci)** mediante técnicas de procesamiento de texto, redes de coocurrencia y mapeo cuantitativo de disciplinas, generando como resultado final una actualización del clásico **Diagrama Mariposa (*Web Science Butterfly Heat Map*)**.

---

## 1. Arquitectura Común (Pipeline de 5 Fases)

Aunque cada versión varía en la fuente de datos (títulos vs. texto completo, un año vs. varios años), todos los scripts comparten una misma estructura modular dividida en **5 bloques**:

1. **Carga y preparación del corpus:** Lectura de archivos bibliográficos (`.bib`) y/o extracción de texto completo desde archivos `.pdf` (eliminando la sección de `REFERENCES` para evitar ruido bibliográfico).
2. **Extracción y normalización de tópicos:** Uso de expresiones regulares (`NORMALIZATION_MAP`) para agrupar sinónimos y variantes terminológicas en **15 tópicos canónicos** (ej. *LLMs & GenAI*, *Misinformation*, *Social Media*, etc.).
3. **Red de coocurrencia y centralidad:** Construcción de un grafo no dirigido con `NetworkX` donde los nodos son los tópicos y las aristas representan su aparición conjunta en un mismo artículo. Se calcula la **centralidad de intermediación (*Betweenness Centrality*)** para identificar los «nodos puente» entre áreas.
4. **Mapeo cuantitativo a disciplinas:** Asignación de los tópicos a **13 disciplinas** de la Web Science (`DISCIPLINE_MAPPING`). La puntuación de cada disciplina se calcula combinando volumen y rol estructural:
   $$\text{Score} = \sum \text{Frecuencia} + 10 \times \sum \text{Betweenness}$$
5. **Visualización (Red y Diagrama Mariposa):** Generación y exportación en alta resolución (`300 dpi`) de la red de coocurrencia y del *Butterfly Heat Map*, coloreando cada disciplina en verde (muy representada), amarillo (moderadamente representada) o rojo (infra-representada / ausente) según los umbrales calibrados para cada versión.

---

## 2. Tabla Comparativa de Versiones

| Versión | Fuente de datos | Cobertura temporal | Filtro de tópicos | Umbrales (Verde / Amarillo) | Salidas principales |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Versión 0** | Títulos desde 1 archivo `.bib` | WebSci 2026 | $\ge 1$ coincidencia | $\ge 5.0$ / $\ge 1.0$ | `red_coocurrencia_2026.png`<br>`mariposa_websci_2026.png` |
| **Versión 1 (OpenAlex)** | Texto completo (PDFs en abierto vía API) | WebSci 2026 | $\ge 1$ coincidencia | $\ge 5.0$ / $\ge 1.0$ | `websci_2026_fulltext.csv`<br>`red_coocurrencia_2026.png`<br>`mariposa_websci_2026.png` |
| **Versión 1 (Zotero/Local)** | Texto completo (carpeta local de PDFs) | WebSci 2026 | $\ge 1$ coincidencia | $\ge 5.0$ / $\ge 1.0$ | `websci_2026_fulltext.csv`<br>`red_coocurrencia_2026.png`<br>`mariposa_websci_2026.png` |
| **Versión 2** | Texto completo (PDFs en abierto vía API) | WebSci 2025 + 2026 | $\ge 3$ coincidencias | $\ge 25.0$ / $\ge 5.0$ | `websci_2025_2026_fulltext.csv`<br>`red_coocurrencia_2025_2026.png`<br>`mariposa_websci_2025_2026.png` |
| **Versión 3** | 100 % de los títulos desde todos los `.bib` | WebSci 2025 + 2026 | $\ge 1$ coincidencia | $\ge 15.0$ / $\ge 3.0$ | `red_coocurrencia_titulos_2025_2026.png`<br>`mariposa_titulos_2025_2026.png` |

---

## 3. Explicación Detallada por Versión

### Versión 0: Análisis inicial sobre títulos (WebSci 2026)
Es el prototipo base del proyecto. Permite obtener una radiografía rápida de la conferencia sin necesidad de descargar PDFs.

* **Funcionamiento:** Lee directamente un único archivo `.bib` (`q[toc%3Adb%2Fconf%2Fwebsci%2Fwebsci2026.bht%3A]2026-12-02.bib`), filtra únicamente las entradas `@inproceedings` (ignorando el registro general `@proceedings`) y limpia los títulos eliminando saltos de línea y llaves de LaTeX (`{}`).
* **Análisis:** Aplica el diccionario base de 15 tópicos buscando al menos una mención por título (`re.search`), construye la red de coocurrencia y dibuja el diagrama mariposa con umbrales bajos ($\ge 5.0$ para verde y $\ge 1.0$ para amarillo) adecuados al tamaño reducido de un corpus de títulos de un solo año.
* **Limitación principal:** Al analizar solo títulos, puede perder matices metodológicos o temas secundarios que solo aparecen en el cuerpo del artículo.

---

### Versión 1 (Variante A): Texto completo en abierto vía OpenAlex (WebSci 2026)
Evoluciona la Versión 0 para pasar del análisis de títulos al **análisis de texto completo**, automatizando la descarga de artículos en acceso abierto.

* **Descarga automática:** Extrae los DOI de las entradas `@inproceedings` del archivo `.bib` de 2026 y consulta la API pública de **OpenAlex** (`https://api.openalex.org/works/https://doi.org/{doi}`). Busca el enlace al PDF en `best_oa_location` o en el listado de `locations`.
* **Procesamiento de PDFs:** Si el archivo descargado es un PDF válido (comprobando la cabecera `%PDF`), lo guarda en la carpeta `pdfs_websci2026/`, extrae todo su texto con `pypdf.PdfReader` y recorta el contenido a partir de la palabra `REFERENCES` para que las citas a otros trabajos no contaminen el conteo de tópicos.
* **Persistencia:** Exporta el corpus procesado a `websci_2026_fulltext.csv` (incluyendo DOI, título, nombre de archivo, número de páginas y texto completo).
* **Limitación principal:** Depende de la disponibilidad en abierto en OpenAlex; los artículos bajo muro de pago quedan fuera del análisis.

---

### Versión 1 (Variante B): Texto completo vía Zotero / Carpeta local (WebSci 2026)
Es la alternativa offline a la Variante A, pensada para cuando los PDFs se han descargado previamente mediante acceso institucional o gestores bibliográficos como **Zotero**.

* **Funcionamiento:** En lugar de consultar OpenAlex, recorre de forma recursiva (`os.walk`) una carpeta local definida en `CARPETA_ORIGEN` buscando todos los archivos `.pdf`.
* **Procesamiento y salida:** Aplica exactamente la misma lógica de extracción de texto, eliminación de referencias, generación de `websci_2026_fulltext.csv`, cálculo de centralidad y creación de los gráficos que la Variante A.
* **Ventaja:** Permite analizar artículos cerrados sin depender de APIs externas ni límites de descarga.

---

### Versión 2: Texto completo en abierto multi-año y filtrado estricto (WebSci 2025–2026)
Amplía el alcance temporal a dos ediciones de la conferencia (2025 y 2026) e introduce mejoras clave de precisión y eficiencia para trabajar con texto completo.

* **Carga multi-archivo y caché:** Usa `glob.glob("*.bib")` para detectar automáticamente todos los archivos `.bib` del directorio, extrayendo también el año (`year`). Además, comprueba si el PDF ya existe en `pdfs_websci_2025_2026/` antes de volver a descargarlo de OpenAlex, ahorrando tiempo en ejecuciones repetidas.
* **Diccionario ampliado:** Enriquece `NORMALIZATION_MAP` con términos más recientes y específicos (como `gpt-4o`, `genai`, `tiktok`, `discord`, `defi`, `crypto`, `gnn`, `agent-based`, `censorship`, etc.).
* **Control de falsos positivos (`min_hits=3`):** Al analizar artículos completos de varias páginas, una sola mención casual de una palabra puede generar ruido. Por ello, esta versión exige al menos **3 apariciones** (`len(re.findall(...)) >= 3`) para asignar un tópico a un documento.
* **Recalibración:** Ajusta los umbrales de color del diagrama mariposa a $\ge 25.0$ (verde) y $\ge 5.0$ (amarillo), y actualiza las etiquetas de subtópicos del gráfico para reflejar las temáticas de 2025–2026.

---

### Versión 3: Análisis completo sobre el 100 % de los títulos (WebSci 2025–2026)
Combina la cobertura multi-año y el diccionario ampliado de la Versión 2 con la cobertura total de la Versión 0, eliminando el sesgo de acceso abierto.

* **Cobertura del 100 %:** Carga automáticamente todos los `.bib` de 2025 y 2026 con `glob.glob` y analiza los títulos de todos los artículos publicados, independientemente de si tienen PDF en abierto o no.
* **Adaptación a texto corto:** Mantiene el `NORMALIZATION_MAP` ampliado de la Versión 2, pero vuelve a `min_hits=1` (`re.search`), ya que en un título es suficiente una única mención para identificar el tema principal.
* **Recalibración de umbrales:** Ajusta los umbrales de puntuación para un corpus aproximado de ~100 títulos ($\ge 15.0$ para verde y $\ge 3.0$ para amarillo) y guarda las imágenes diferenciadas como `red_coocurrencia_titulos_2025_2026.png` y `mariposa_titulos_2025_2026.png`.

---

## 4. Requisitos e Instalación

Para ejecutar los scripts es necesario contar con Python 3 y las siguientes librerías (dependiendo de la versión utilizada):

```bash
pip install pandas networkx matplotlib requests pypdf
```

* `pandas`, `networkx`, `matplotlib`: Requeridas en todas las versiones para el manejo de datos, cálculo de grafos y generación de gráficos.
* `requests`: Requerida en las versiones con descarga automática vía OpenAlex (**Versión 1A** y **Versión 2**).
* `pypdf`: Requerida en las versiones de análisis de texto completo (**Versión 1A**, **Versión 1B** y **Versión 2**).