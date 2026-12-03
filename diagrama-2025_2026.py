import os
import re
import time
from itertools import combinations
from collections import Counter
import requests
import pandas as pd
import networkx as nx
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse
from pypdf import PdfReader

# ==============================================================================
# 1. CARGA DE AMBOS .BIB (2025 + 2026), DESCARGA DE PDFs Y EXTRACCIÓN DE TEXTO
# ==============================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

ARCHIVOS_BIB = [
    ("2025", os.path.join(BASE_DIR, "q[toc%3Adb%2Fconf%2Fwebsci%2Fwebsci2025.bht%3A]2026-12-03.bib")),
    ("2026", os.path.join(BASE_DIR, "q[toc%3Adb%2Fconf%2Fwebsci%2Fwebsci2026.bht%3A]2026-12-02.bib")),
]

CARPETA_PDFS = os.path.join(BASE_DIR, "pdfs_websci_2025_2026")
os.makedirs(CARPETA_PDFS, exist_ok=True)

articulos = []
for anio, ruta_bib in ARCHIVOS_BIB:
    with open(ruta_bib, "r", encoding="utf-8") as f:
        contenido = f.read()
    entradas = re.findall(r"@inproceedings\{(.*?)\n\}", contenido, flags=re.DOTALL)
    for e in entradas:
        m_doi = re.search(r"doi\s*=\s*\{(.*?)\}", e)
        m_title = re.search(r"title\s*=\s*\{(.*?)\},\s*\n", e, flags=re.DOTALL)
        if m_doi:
            titulo = re.sub(r"\s+", " ", m_title.group(1)).replace("{", "").replace("}", "").strip() if m_title else ""
            articulos.append((anio, m_doi.group(1).strip(), titulo))

print(f"Encontrados {len(articulos)} artículos totales (2025 + 2026). Procesando PDFs...\n")

headers = {"User-Agent": "Mozilla/5.0 (Academic Research Script)"}
registros = []

for i, (anio, doi, titulo) in enumerate(articulos, 1):
    nombre_pdf = f"{anio}_{doi.replace('/', '_')}.pdf"
    ruta_pdf = os.path.join(CARPETA_PDFS, nombre_pdf)

    try:
        # Si el PDF no existe aún en local, lo busca y descarga vía OpenAlex
        if not os.path.exists(ruta_pdf):
            r = requests.get(f"https://api.openalex.org/works/https://doi.org/{doi}", timeout=15)
            if r.status_code != 200:
                print(f"[{i}/{len(articulos)}] ({anio}) Sin datos en OpenAlex: {doi}")
                continue

            data = r.json()
            pdf_url = (data.get("best_oa_location") or {}).get("pdf_url")
            if not pdf_url:
                for loc in data.get("locations", []):
                    if loc.get("pdf_url"):
                        pdf_url = loc["pdf_url"]
                        break

            if not pdf_url:
                print(f"[{i}/{len(articulos)}] ({anio}) No disponible en abierto: {doi}")
                continue

            pdf_resp = requests.get(pdf_url, headers=headers, timeout=30)
            if pdf_resp.status_code == 200 and b"%PDF" in pdf_resp.content[:10]:
                with open(ruta_pdf, "wb") as out:
                    out.write(pdf_resp.content)
            else:
                print(f"[{i}/{len(articulos)}] ({anio}) Bloqueado o no es PDF directo: {doi}")
                continue

            time.sleep(0.3)

        # Extraer texto completo del PDF (ya sea recién descargado o reutilizado)
        reader = PdfReader(ruta_pdf)
        texto = "\n".join(page.extract_text() or "" for page in reader.pages)
        texto = re.split(r"\bREFERENCES\b", texto, flags=re.IGNORECASE)[0]
        texto = re.sub(r"\s+", " ", texto).strip()

        registros.append({
            "year": anio,
            "doi": doi,
            "title": titulo,
            "archivo": nombre_pdf,
            "num_paginas": len(reader.pages),
            "texto_completo": texto
        })
        print(f"[{i}/{len(articulos)}] ({anio}) OK ({len(reader.pages)} págs): {nombre_pdf}")

    except Exception as ex:
        print(f"[{i}/{len(articulos)}] ({anio}) Error en {doi}: {ex}")

df = pd.DataFrame(registros)
ruta_csv = os.path.join(BASE_DIR, "websci_2025_2026_fulltext.csv")
df.to_csv(ruta_csv, index=False, encoding="utf-8-sig")
print(f"\nGuardados {len(df)}/{len(articulos)} artículos en 'websci_2025_2026_fulltext.csv'\n")

if df.empty:
    raise SystemExit("No se pudo procesar ningún PDF.")

corpus = df["texto_completo"].fillna("").tolist()

# ==============================================================================
# 2. EXTRACCIÓN DE TÓPICOS, LIMPIEZA Y NORMALIZACIÓN
# ==============================================================================
NORMALIZATION_MAP = {
    r"large language models?|language models?|llms?|gpt-4o|genai|multimodal|generative ai|agentic ai|transformer|in-context learning": "LLMs & GenAI",
    r"misinformation|disinformation|fake news|manipulation|deceptive|fact-check": "Misinformation",
    r"political|politicized|elections|government|policing|legislative|conflict|censorship": "Political Discourse",
    r"polarization|disagreement|toxicity|hostility|fringe|anti-trans|hate|violence": "Polarization & Toxicity",
    r"news|framing|media representation|credibility|reliability|documentaries": "News Credibility & Framing",
    r"social media|cross-platform|multi-platform|truth social|youtube|reddit|instagram|telegram|twitter|tumblr|tiktok|discord|twitch|facebook|meta": "Social Media",
    r"mastodon|fediverse|decentralized|web3|hypermedia|hyperlinks|redirection|friend\.tech": "Decentralized Web & Links",
    r"bias|stereotypes|fairness|ethical|design justice|gendered|gender|race|global north|explainability|moral": "Bias & Fairness",
    r"knowledge representations|wikidata|grokipedia|semantic|named entities": "Knowledge Graphs",
    r"graph|gnn|markov|clustering|metric learning|influence maximization|ranking|time series|agent-based": "Graph & ML Modeling",
    r"web archives|geocities|web-tracking|web pages|web search|google search|github": "Web Archives & Tracking",
    r"uncanny valley|cognitive|trauma|persuasion|psychological|suicidal|counselling|addiction|sentiment|curiosity": "Cognitive & Psychology",
    r"moderation|moderator|accountability|regulation|cybercrime|safety|privacy|security|pseudonymity|ddos|retracted": "Governance & Law",
    r"decentralized finance|defi|crypto|meme coin|rug pull|betting|incentive|creator economy|gambling|advertising|spending|commercial|amazon": "Digital Economics",
    r"social networks|communities|community|fandom|social movement|mobilization|belonging|migration|social capital": "Online Communities"
}

def extract_topics(text, min_hits=3):
    text_low = text.lower()
    found = []
    for pattern, canonical in NORMALIZATION_MAP.items():
        if len(re.findall(pattern, text_low)) >= min_hits:
            found.append(canonical)
    return found

doc_topics = [extract_topics(doc, min_hits=3) for doc in corpus]

topic_counts = Counter(t for topics in doc_topics for t in topics)
print("=== TOP TÓPICOS NORMALIZADOS (2025–2026) ===")
for topic, count in topic_counts.most_common(15):
    print(f"  {topic:<28} : {count}")

# ==============================================================================
# 3. RED DE COOCURRENCIA Y CENTRALIDAD DE INTERMEDIACIÓN (Betweenness)
# ==============================================================================
G = nx.Graph()
for topics in doc_topics:
    for t in topics:
        G.add_node(t, freq=topic_counts[t])
    for t1, t2 in combinations(sorted(topics), 2):
        if G.has_edge(t1, t2):
            G[t1][t2]["weight"] += 1
        else:
            G.add_edge(t1, t2, weight=1)

betweenness = nx.betweenness_centrality(G, normalized=True)
print("\n=== TOP BETWEENNESS CENTRALITY (NODOS PUENTE) ===")
for topic, score in sorted(betweenness.items(), key=lambda x: x[1], reverse=True)[:8]:
    print(f"  {topic:<28} : {score:.3f}")

plt.figure(figsize=(11, 7))
pos = nx.spring_layout(G, seed=42, k=0.9)
node_sizes = [350 + topic_counts[n] * 120 for n in G.nodes()]
node_colors = [betweenness[n] for n in G.nodes()]

nx.draw_networkx_edges(G, pos, alpha=0.35, edge_color="#7f8c8d", width=1.5)
nodes = nx.draw_networkx_nodes(
    G, pos, node_size=node_sizes, node_color=node_colors,
    cmap=plt.cm.YlGn, edgecolors="#2c3e50"
)
nx.draw_networkx_labels(G, pos, font_size=8.5, font_weight="bold")
plt.colorbar(nodes, label="Betweenness Centrality")
plt.title("Red de Coocurrencia de Tópicos (WebSci 2025–2026)", fontsize=13, fontweight="bold")
plt.axis("off")
plt.tight_layout()
plt.savefig(os.path.join(BASE_DIR, "red_coocurrencia_2025_2026.png"), dpi=300)
plt.show()

# ==============================================================================
# 4. MAPEO CUANTITATIVO A DISCIPLINAS
# ==============================================================================
DISCIPLINE_MAPPING = {
    "Artificial Intelligence": ["LLMs & GenAI", "Bias & Fairness"],
    "Computer Science":        ["Knowledge Graphs", "Graph & ML Modeling", "Web Archives & Tracking"],
    "Sociology":               ["Online Communities", "Polarization & Toxicity", "Misinformation"],
    "Socio-cultural":          ["Bias & Fairness", "Online Communities"],
    "Media":                   ["News Credibility & Framing", "Social Media", "Misinformation"],
    "Politics & Governance":   ["Political Discourse", "Governance & Law", "Polarization & Toxicity"],
    "Web Engineering":         ["Decentralized Web & Links", "Web Archives & Tracking"],
    "Mathematics":             ["Graph & ML Modeling"],
    "Psychology":              ["Cognitive & Psychology"],
    "Law":                     ["Governance & Law"],
    "Economics":               ["Digital Economics"],
    "Biology":                 [],
    "Ecology":                 []
}

discipline_scores = {}
for disc, mapped_topics in DISCIPLINE_MAPPING.items():
    freq_sum = sum(topic_counts[t] for t in mapped_topics)
    betw_sum = sum(betweenness.get(t, 0) for t in mapped_topics)
    discipline_scores[disc] = freq_sum + (10 * betw_sum)

print("\n=== PUNTUACIÓN POR DISCIPLINA (2025–2026) ===")
for disc, score in sorted(discipline_scores.items(), key=lambda x: x[1], reverse=True):
    print(f"  {disc:<25} : {score:.2f}")

# Umbrales calibrados para corpus combinado 2025+2026 en texto completo
# (Si ves demasiados verdes o amarillos, ajusta estos dos números mirando la tabla impresa arriba)
UMBRAL_VERDE = 25.0
UMBRAL_AMARILLO = 5.0

def get_heat_color(score):
    if score >= UMBRAL_VERDE:
        return "#6BCB77"  # Verde: Muy representada
    elif score >= UMBRAL_AMARILLO:
        return "#FFD93D"  # Amarillo: Moderadamente representada
    else:
        return "#FF6B6B"  # Rojo: Infra-representada / Ausente

# ==============================================================================
# 5. GENERACIÓN DEL DIAGRAMA MARIPOSA (HEAT MAP 2025–2026)
# ==============================================================================
fig, ax = plt.subplots(figsize=(14, 9.5))
ax.set_xlim(-6.5, 6.5)
ax.set_ylim(-5.3, 4.8)
ax.set_aspect("equal")
ax.axis("off")

wings = [
    ((-2.5, 1.0), 7.5, 3.6, -28),
    ((-2.5, -1.5), 7.2, 3.4, 24),
    ((2.5, 1.0), 7.5, 3.6, 28),
    ((2.5, -1.5), 7.2, 3.4, -24),
]
for center, w, h, angle in wings:
    ax.add_patch(Ellipse(center, w, h, angle=angle, fill=False,
                         linestyle=":", linewidth=2.2, edgecolor="#8e44ad", alpha=0.6))

NODES_LAYOUT = {
    "Computer Science":      ((0.0, 3.2),  1.35, "Knowledge Graphs\nGraph & ML Modeling\nWeb Archives"),
    "Artificial Intelligence":((1.1, 1.3), 1.45, "LLMs & GenAI\nMultimodal AI\nBias Auditing"),
    "Web Engineering":       ((-1.5, 1.8), 1.25, "Mastodon & Links\nWeb Tracking\nWeb Archives"),
    "Mathematics":           ((-4.0, 2.2), 1.35, "Graph Theory\nGNNs & Time Series\nInfluence Max."),
    "Psychology":            ((-2.8, 0.2), 1.25, "Uncanny Valley\nTrauma & Mental Health\nSentiment & Curiosity"),
    "Sociology":             ((-1.5, -1.6),1.35, "Online Communities\nPolarization & Toxicity\nSocial Movements"),
    "Biology":               ((-4.2, -1.3),1.10, "Evolutionary Dyn.\nSystems Biology"),
    "Ecology":               ((-3.8, -2.9),1.15, "Ecosystems\nDigital Biosphere"),
    "Socio-cultural":        ((1.2, -0.5), 1.35, "Fairness & Ethics\nGender & Moral Frames\nGlobal North/South"),
    "Politics & Governance": ((1.1, -2.3), 1.30, "Political Discourse\nElections & Censorship\nPlatform Moderation"),
    "Economics":             ((4.2, 2.0),  1.25, "DeFi & Crypto\nPolitical Ads\nGambling & Incentives"),
    "Law":                   ((3.6, 0.2),  1.25, "Cybercrime & DDoS\nYouth Safety\nPrivacy & Accountability"),
    "Media":                 ((3.6, -1.8), 1.35, "News Credibility\nConflict Framing\nCross-Platform"),
}

for disc, ((x, y), r, subtopics) in NODES_LAYOUT.items():
    color = get_heat_color(discipline_scores[disc])
    circle = Circle((x, y), r, facecolor=color, edgecolor="white", linewidth=1.5, alpha=0.68)
    ax.add_patch(circle)
    ax.text(x, y + 0.35, disc, ha="center", va="center", fontsize=10.5, fontweight="bold", color="#1a1a1a")
    ax.text(x, y - 0.32, subtopics, ha="center", va="center", fontsize=8.0, color="#2c3e50")

legend_items = [
    ("#6BCB77", f"Muy representada (Score ≥ {UMBRAL_VERDE})"),
    ("#FFD93D", f"Moderadamente representada ({UMBRAL_AMARILLO} ≤ Score < {UMBRAL_VERDE})"),
    ("#FF6B6B", f"Infra-representada / Ausente (Score < {UMBRAL_AMARILLO})")
]
for i, (col, label) in enumerate(legend_items):
    ax.add_patch(Circle((-6.0, -4.2 - i*0.42), 0.14, facecolor=col, alpha=0.8))
    ax.text(-5.7, -4.2 - i*0.42, label, va="center", fontsize=9, color="#2c3e50")

ax.set_title("Web Science Butterfly Heat Map (WebSci 2025–2026)", fontsize=16, fontweight="bold", pad=12)
plt.tight_layout()
plt.savefig(os.path.join(BASE_DIR, "mariposa_websci_2025_2026.png"), dpi=300, bbox_inches="tight")
plt.show()