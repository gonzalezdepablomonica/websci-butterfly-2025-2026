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
# 1. DESCARGA AUTOMÁTICA DE PDFs (OpenAlex) Y EXTRACCIÓN DE TEXTO COMPLETO
# ==============================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ARCHIVO_BIB = os.path.join(BASE_DIR, "q[toc%3Adb%2Fconf%2Fwebsci%2Fwebsci2026.bht%3A]2026-12-02.bib")
CARPETA_PDFS = os.path.join(BASE_DIR, "pdfs_websci2026")
os.makedirs(CARPETA_PDFS, exist_ok=True)

with open(ARCHIVO_BIB, "r", encoding="utf-8") as f:
    contenido = f.read()

entradas = re.findall(r"@inproceedings\{(.*?)\n\}", contenido, flags=re.DOTALL)
articulos = []
for e in entradas:
    m_doi = re.search(r"doi\s*=\s*\{(.*?)\}", e)
    m_title = re.search(r"title\s*=\s*\{(.*?)\},\s*\n", e, flags=re.DOTALL)
    if m_doi:
        titulo = re.sub(r"\s+", " ", m_title.group(1)).replace("{", "").replace("}", "").strip() if m_title else ""
        articulos.append((m_doi.group(1).strip(), titulo))

print(f"Encontrados {len(articulos)} artículos en el .bib. Buscando PDFs en abierto...\n")

headers = {"User-Agent": "Mozilla/5.0 (Academic Research Script)"}
registros = []

for i, (doi, titulo) in enumerate(articulos, 1):
    try:
        r = requests.get(f"https://api.openalex.org/works/https://doi.org/{doi}", timeout=15)
        if r.status_code != 200:
            print(f"[{i}/{len(articulos)}] Sin datos en OpenAlex: {doi}")
            continue

        data = r.json()
        pdf_url = (data.get("best_oa_location") or {}).get("pdf_url")
        if not pdf_url:
            for loc in data.get("locations", []):
                if loc.get("pdf_url"):
                    pdf_url = loc["pdf_url"]
                    break

        if not pdf_url:
            print(f"[{i}/{len(articulos)}] No disponible en abierto: {doi}")
            continue

        pdf_resp = requests.get(pdf_url, headers=headers, timeout=30)
        if pdf_resp.status_code == 200 and b"%PDF" in pdf_resp.content[:10]:
            nombre_pdf = doi.replace("/", "_") + ".pdf"
            ruta_pdf = os.path.join(CARPETA_PDFS, nombre_pdf)
            with open(ruta_pdf, "wb") as out:
                out.write(pdf_resp.content)

            reader = PdfReader(ruta_pdf)
            texto = "\n".join(page.extract_text() or "" for page in reader.pages)
            texto = re.split(r"\bREFERENCES\b", texto, flags=re.IGNORECASE)[0]
            texto = re.sub(r"\s+", " ", texto).strip()

            registros.append({
                "doi": doi,
                "title": titulo,
                "archivo": nombre_pdf,
                "num_paginas": len(reader.pages),
                "texto_completo": texto
            })
            print(f"[{i}/{len(articulos)}] OK ({len(reader.pages)} págs): {nombre_pdf}")
        else:
            print(f"[{i}/{len(articulos)}] Bloqueado o no es PDF directo: {doi}")

    except Exception as ex:
        print(f"[{i}/{len(articulos)}] Error en {doi}: {ex}")

    time.sleep(0.3)

df = pd.DataFrame(registros)
df.to_csv("websci_2026_fulltext.csv", index=False, encoding="utf-8-sig")
print(f"\nGuardados {len(df)}/{len(articulos)} artículos en 'websci_2026_fulltext.csv'\n")

if df.empty:
    raise SystemExit("No se pudo descargar ningún PDF. Prueba la Opción 2 con Zotero.")

corpus = df["texto_completo"].fillna("").tolist()

# ==============================================================================
# 2. EXTRACCIÓN DE TÓPICOS, LIMPIEZA Y NORMALIZACIÓN
# ==============================================================================
NORMALIZATION_MAP = {
    r"large language models?|language models?|llms?|multimodal|generative ai|agentic ai|transformer": "LLMs & GenAI",
    r"misinformation|disinformation|fake news|manipulation": "Misinformation",
    r"political|politicized|elections|government|policing": "Political Discourse",
    r"polarization|disagreement|toxicity|hostility|fringe": "Polarization & Toxicity",
    r"news|framing|media representation|credibility": "News Credibility & Framing",
    r"social media|cross-platform|multi-platform|truth social|youtube|reddit|instagram|telegram|twitter|tumblr|meta": "Social Media",
    r"mastodon|fediverse|decentralized|web3|hypermedia|hyperlinks": "Decentralized Web & Links",
    r"bias|stereotypes|fairness|ethical|design justice|gendered|global north|explainability": "Bias & Fairness",
    r"knowledge representations|wikidata|grokipedia|semantic": "Knowledge Graphs",
    r"graph|markov|clustering|metric learning|influence maximization|ranking": "Graph & ML Modeling",
    r"web archives|geocities|web-tracking|web pages|web search": "Web Archives & Tracking",
    r"uncanny valley|cognitive|trauma|persuasion|psychological|suicidal|counselling|addiction|sentiment": "Cognitive & Psychology",
    r"moderation|accountability|regulation|cybercrime|safety|privacy|security|pseudonymity": "Governance & Law",
    r"decentralized finance|defi|incentive|creator economy|gambling|advertising|spending|commercial": "Digital Economics",
    r"social networks|communities|community|fandom|social movement|belonging|migration": "Online Communities"
}

def extract_topics(text):
    text_low = text.lower()
    found = set()
    for pattern, canonical in NORMALIZATION_MAP.items():
        if re.search(pattern, text_low):
            found.add(canonical)
    return list(found)

doc_topics = [extract_topics(doc) for doc in corpus]

topic_counts = Counter(t for topics in doc_topics for t in topics)
print("=== TOP TÓPICOS NORMALIZADOS ===")
for topic, count in topic_counts.most_common(10):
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
node_sizes = [350 + topic_counts[n] * 250 for n in G.nodes()]
node_colors = [betweenness[n] for n in G.nodes()]

nx.draw_networkx_edges(G, pos, alpha=0.35, edge_color="#7f8c8d", width=1.5)
nodes = nx.draw_networkx_nodes(
    G, pos, node_size=node_sizes, node_color=node_colors,
    cmap=plt.cm.YlGn, edgecolors="#2c3e50"
)
nx.draw_networkx_labels(G, pos, font_size=8.5, font_weight="bold")
plt.colorbar(nodes, label="Betweenness Centrality")
plt.title("Red de Coocurrencia de Tópicos (WebSci 2026 - Full Text)", fontsize=13, fontweight="bold")
plt.axis("off")
plt.tight_layout()
plt.savefig("red_coocurrencia_2026.png", dpi=300)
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

print("\n=== PUNTUACIÓN POR DISCIPLINA ===")
for disc, score in sorted(discipline_scores.items(), key=lambda x: x[1], reverse=True):
    print(f"  {disc:<25} : {score:.2f}")

def get_heat_color(score):
    if score >= 5.0:
        return "#6BCB77"  # Verde: Muy representada
    elif score >= 1.0:
        return "#FFD93D"  # Amarillo: Moderadamente representada
    else:
        return "#FF6B6B"  # Rojo: Infra-representada / Ausente

# ==============================================================================
# 5. GENERACIÓN DEL DIAGRAMA MARIPOSA (HEAT MAP 2026)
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
    "Web Engineering":       ((-1.5, 1.8), 1.25, "Hypermedia & Links\nWeb Tracking\nWeb Archives"),
    "Mathematics":           ((-4.0, 2.2), 1.35, "Graph Theory\nMetric Learning\nInfluence Max."),
    "Psychology":            ((-2.8, 0.2), 1.25, "Mental Health\nAddiction\nSentiment & NLP"),
    "Sociology":             ((-1.5, -1.6),1.35, "Online Communities\nPolarization & Toxicity\nSocial Movements"),
    "Biology":               ((-4.2, -1.3),1.10, "Evolutionary Dyn.\nSystems Biology"),
    "Ecology":               ((-3.8, -2.9),1.15, "Ecosystems\nDigital Biosphere"),
    "Socio-cultural":        ((1.2, -0.5), 1.35, "Fairness & Ethics\nGender & Bias\nFandom Dynamics"),
    "Politics & Governance": ((1.1, -2.3), 1.30, "Political Discourse\nElections\nPublic Security"),
    "Economics":             ((4.2, 2.0),  1.25, "Political Ads\nCommercial Video\nIncentive Design"),
    "Law":                   ((3.6, 0.2),  1.25, "Cybercrime\nPrivacy & Safety\nVerification"),
    "Media":                 ((3.6, -1.8), 1.35, "News Coverage\nFraming\nCross-Platform"),
}

for disc, ((x, y), r, subtopics) in NODES_LAYOUT.items():
    color = get_heat_color(discipline_scores[disc])
    circle = Circle((x, y), r, facecolor=color, edgecolor="white", linewidth=1.5, alpha=0.68)
    ax.add_patch(circle)
    ax.text(x, y + 0.35, disc, ha="center", va="center", fontsize=10.5, fontweight="bold", color="#1a1a1a")
    ax.text(x, y - 0.32, subtopics, ha="center", va="center", fontsize=8.0, color="#2c3e50")

legend_items = [
    ("#6BCB77", "Muy representada (Score ≥ 5.0)"),
    ("#FFD93D", "Moderadamente representada (1.0 ≤ Score < 5.0)"),
    ("#FF6B6B", "Infra-representada / Ausente (Score < 1.0)")
]
for i, (col, label) in enumerate(legend_items):
    ax.add_patch(Circle((-6.0, -4.2 - i*0.42), 0.14, facecolor=col, alpha=0.8))
    ax.text(-5.7, -4.2 - i*0.42, label, va="center", fontsize=9, color="#2c3e50")

ax.set_title("Web Science Butterfly Heat Map (WebSci 2026 - Full Text)", fontsize=16, fontweight="bold", pad=12)
plt.tight_layout()
plt.savefig("mariposa_websci_2026.png", dpi=300, bbox_inches="tight")
plt.show()