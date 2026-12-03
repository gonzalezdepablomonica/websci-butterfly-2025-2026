import os
import re
import glob
from itertools import combinations
from collections import Counter
import networkx as nx
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse

# ==============================================================================
# 1. CARGA AUTOMÁTICA DE TODOS LOS .BIB (2025 + 2026) -> 100 % DE LOS TÍTULOS
# ==============================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
rutas_bib = sorted(glob.glob(os.path.join(BASE_DIR, "*.bib")))

if not rutas_bib:
    raise SystemExit(f"No hay ningún archivo .bib en: {BASE_DIR}")

print("Archivos .bib encontrados:", [os.path.basename(r) for r in rutas_bib])

corpus = []
for ruta_bib in rutas_bib:
    with open(ruta_bib, "r", encoding="utf-8") as f:
        contenido = f.read()
    entradas = re.findall(r"@inproceedings\{(.*?)\n\}", contenido, flags=re.DOTALL)
    for e in entradas:
        m_title = re.search(r"title\s*=\s*\{(.*?)\},\s*\n", e, flags=re.DOTALL)
        if m_title:
            titulo = re.sub(r"\s+", " ", m_title.group(1))
            titulo = titulo.replace("{", "").replace("}", "").strip()
            corpus.append(titulo)

print(f"Cargados {len(corpus)} artículos completos (100 % de los títulos 2025 + 2026)\n")

# ==============================================================================
# 2. EXTRACCIÓN DE TÓPICOS, LIMPIEZA Y NORMALIZACIÓN (min_hits=1 para títulos)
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

def extract_topics(text):
    text_low = text.lower()
    found = []
    for pattern, canonical in NORMALIZATION_MAP.items():
        if re.search(pattern, text_low):
            found.append(canonical)
    return found

doc_topics = [extract_topics(doc) for doc in corpus]

topic_counts = Counter(t for topics in doc_topics for t in topics)
print("=== TOP TÓPICOS NORMALIZADOS (TÍTULOS 2025–2026) ===")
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
node_sizes = [350 + topic_counts[n] * 140 for n in G.nodes()]
node_colors = [betweenness[n] for n in G.nodes()]

nx.draw_networkx_edges(G, pos, alpha=0.35, edge_color="#7f8c8d", width=1.5)
nodes = nx.draw_networkx_nodes(
    G, pos, node_size=node_sizes, node_color=node_colors,
    cmap=plt.cm.YlGn, edgecolors="#2c3e50"
)
nx.draw_networkx_labels(G, pos, font_size=8.5, font_weight="bold")
plt.colorbar(nodes, label="Betweenness Centrality")
plt.title("Red de Coocurrencia de Tópicos (WebSci 2025–2026 - Títulos)", fontsize=13, fontweight="bold")
plt.axis("off")
plt.tight_layout()
plt.savefig(os.path.join(BASE_DIR, "red_coocurrencia_titulos_2025_2026.png"), dpi=300)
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

print("\n=== PUNTUACIÓN POR DISCIPLINA (TÍTULOS 2025–2026) ===")
for disc, score in sorted(discipline_scores.items(), key=lambda x: x[1], reverse=True):
    print(f"  {disc:<25} : {score:.2f}")

# Umbrales calibrados para ~100 títulos (2025 + 2026)
UMBRAL_VERDE = 15.0
UMBRAL_AMARILLO = 3.0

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

ax.set_title("Web Science Butterfly Heat Map (WebSci 2025–2026 - Títulos)", fontsize=16, fontweight="bold", pad=12)
plt.tight_layout()
plt.savefig(os.path.join(BASE_DIR, "mariposa_titulos_2025_2026.png"), dpi=300, bbox_inches="tight")
plt.show()