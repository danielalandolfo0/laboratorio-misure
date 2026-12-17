"""Nucleo matematico dell'apprendimento della dissimilarità.

Motore Python attivo: loss, ottimizzazione dei pesi e matrici candidate.
Il fallback corrente è js/metric-learning-python-fallback.js.
Non contiene logica di interfaccia.
"""
import math
from time import perf_counter
from collections.abc import Sequence
from matematica_base import (quantile_lineare, media_dev_std,
                             coseno_sequenziale, pearson_sequenziale,
                             hellinger_demo, jensen_shannon_separata, clr,
                             lunghezza_lcss, dtw_costo_totale as distanza_dtw,
                             dispersione_centrata, gauss_jordan, fattore_cholesky,
                             risolvi_triangolare_inferiore)

GAMMA = 0.05
LAMBDA = 0.01
ITERAZIONI = 1800
PASSO_INIZIALE = 0.18
_PASSI = tuple(PASSO_INIZIALE / math.sqrt(t + 1) for t in range(ITERAZIONI))


def _somma(valori):
    # Somma sequenziale come Array.reduce in JS, anche su Python >= 3.12.
    totale = 0.0
    for v in valori:
        totale += v
    return totale


def _prodotto_scalare(a, b):
    totale = 0.0
    for x, y in zip(a, b):
        totale += x * y
    return totale


def _finito(v):
    return type(v) in (float, int) and math.isfinite(v)


def _valida_problema(deltas, dimensione, gamma, lambda_):
    if type(dimensione) is not int or dimensione < 1:
        raise ValueError("Occorre almeno un blocco.")
    if not _finito(gamma) or gamma < 0:
        raise ValueError("Il margine gamma deve essere finito e non negativo.")
    if not _finito(lambda_) or lambda_ < 0:
        raise ValueError("La regolarizzazione lambda deve essere finita e non negativa.")
    if any(len(delta) != dimensione or any(not _finito(v) for v in delta)
           for delta in deltas):
        raise ValueError("Ogni disuguaglianza deve avere un coefficiente finito per blocco.")


def proiezione_simplesso(valori: Sequence[float]) -> list[float]:
    """Proiezione euclidea su {w >= 0 : sum(w) = 1}.

    La soluzione ha la forma w_j = max(0, v_j - theta), dove theta
    è determinato dal vincolo di somma unitaria. L'ordinamento identifica
    le coordinate positive della soluzione. La funzione è usata sui
    vettori dei pesi aggiornati dall'ottimizzatore.
    """
    if not valori or any(not _finito(v) for v in valori):
        raise ValueError("La proiezione richiede un vettore finito non vuoto.")
    return _proietta(valori)


def _proietta(valori):
    # Il ciclo interno riceve vettori già validati.
    ordinati = sorted(valori, reverse=True)
    parziale = 0.0
    rho = 0
    for i, v in enumerate(ordinati, start=1):
        parziale += v
        if v - (parziale - 1) / i > 0:
            rho = i
    if rho == 0:
        # Fuori dalla scala usuale del problema: evitare una divisione per zero.
        raise ValueError("La proiezione non è numericamente rappresentabile.")
    theta = (_somma(ordinati[:rho]) - 1) / rho
    return [max(0.0, v - theta) for v in valori]


def _obiettivo(pesi, deltas, gamma, lambda_):
    hinge = (_somma(max(0.0, gamma + _prodotto_scalare(pesi, delta))
                    for delta in deltas) / len(deltas)) if deltas else 0.0
    uniforme = 1 / len(pesi)
    return hinge + lambda_ * _somma((w - uniforme) ** 2 for w in pesi)


def funzione_obiettivo(pesi: Sequence[float], deltas: Sequence[Sequence[float]],
                        gamma: float = GAMMA, lambda_: float = LAMBDA) -> float:
    """Media delle hinge loss + penalità quadratica verso i pesi uniformi.

    Per ciascuna disuguaglianza, delta_r è la differenza tra la distanza
    della coppia scelta e quella della coppia alternativa nel blocco r.
    Il margine desiderato corrisponde a w·delta <= -gamma.

    L(w) = mean(max(0, gamma + w·delta)) + lambda * ||w-u||_2^2.
    La funzione è valutabile anche fuori dal simplesso; il vincolo è
    imposto dall'ottimizzatore.
    """
    _valida_problema(deltas, len(pesi), gamma, lambda_)
    if any(not _finito(w) for w in pesi):
        raise ValueError("I pesi devono essere finiti.")
    return _obiettivo(pesi, deltas, gamma, lambda_)


def _sottogradiente(pesi, deltas, gamma, lambda_):
    n = len(pesi)
    gradiente = [0.0] * n
    for delta in deltas:
        # Al punto angoloso della hinge si sceglie il sottogradiente nullo.
        if gamma + _prodotto_scalare(pesi, delta) > 0:
            for r in range(n):
                gradiente[r] += delta[r] / len(deltas)
    uniforme = 1 / n
    for r in range(n):
        gradiente[r] += 2 * lambda_ * (pesi[r] - uniforme)
    return gradiente


def sottogradiente(pesi: Sequence[float], deltas: Sequence[Sequence[float]],
                   gamma: float = GAMMA, lambda_: float = LAMBDA) -> list[float]:
    _valida_problema(deltas, len(pesi), gamma, lambda_)
    if any(not _finito(w) for w in pesi):
        raise ValueError("I pesi devono essere finiti.")
    return _sottogradiente(pesi, deltas, gamma, lambda_)


def ottimizza_pesi(deltas: Sequence[Sequence[float]], dimensione: int,
                   gamma: float = GAMMA, lambda_: float = LAMBDA) -> dict:
    """Metodo del sottogradiente proiettato sul simplesso.

    Inizializzazione uniforme, 1800 iterazioni e passo 0.18/sqrt(t+1).
    Si restituisce l'iterato con il valore obiettivo minimo osservato,
    non necessariamente l'ultimo. È la stessa regola della versione JS;
    non si certifica che il minimo globale sia stato raggiunto.
    """
    _valida_problema(deltas, dimensione, gamma, lambda_)
    uniforme = 1 / dimensione
    pesi = [uniforme] * dimensione
    migliori = pesi[:]
    if not deltas:
        return {"weights": migliori, "objective": 0.0}
    m = len(deltas)
    # Questi coefficienti non dipendono da w.
    medie_delta = [[v / m for v in delta] for delta in deltas]

    def margini(w):
        return [gamma + _prodotto_scalare(w, delta) for delta in deltas]

    def valore(w, h):
        hinge = _somma(max(0.0, v) for v in h) / m
        return hinge + lambda_ * _somma((v - uniforme)**2 for v in w)

    h = margini(pesi)
    minimo = valore(pesi, h)
    cache_attivi = {}
    for passo in _PASSI:
        # La parte hinge è costante a parità di insieme dei vincoli attivi.
        # Chiave esatta; mantieni l'ordine originale delle somme.
        attivi = tuple(k for k, v in enumerate(h) if v > 0)
        base = cache_attivi.get(attivi)
        if base is None:
            base = [0.0] * dimensione
            for k in attivi:
                for r in range(dimensione):
                    base[r] += medie_delta[k][r]
            # Limite locale per contenere la memoria su problemi grandi.
            if len(cache_attivi) < 128:
                cache_attivi[attivi] = base
        gradiente = base[:]
        for r in range(dimensione):
            gradiente[r] += 2 * lambda_ * (pesi[r] - uniforme)
        pesi = _proietta([w - passo * g for w, g in zip(pesi, gradiente)])
        h = margini(pesi)
        corrente = valore(pesi, h)
        if corrente < minimo:
            minimo = corrente
            migliori = pesi[:]
    return {"weights": migliori, "objective": minimo}


# Matrici candidate dell'apprendimento. Le convenzioni qui sono quelle
# del trainer JS, non necessariamente quelle del calcolatore elementare.
def _prepara_mahalanobis(vettori):
    """Equilibra le colonne e fattorizza la covarianza empirica /n.

    La trasformazione affine invertibile per colonna non cambia la
    distanza di Mahalanobis. Il test numerico usa la stessa soglia
    relativa sui pivot di Cholesky sia prima sia dopo il riscalamento
    scelto dall'utente. Non introduce ridge o pseudoinversa.
    """
    if not vettori or len(vettori) <= len(vettori[0]) or not vettori[0]:
        return None
    parametri = []
    for colonna in zip(*vettori):
        pre = 1.0
        origine = colonna[0]
        scarti = [v - origine for v in colonna]
        if any(not math.isfinite(v) for v in scarti):
            pre = max(map(abs, colonna))
            origine = origine / pre
            scarti = [v / pre - origine for v in colonna]
        scala = max(map(abs, scarti))
        if not scala:
            return None
        parametri.append((pre, origine, scala))

    def trasforma(v):
        return [(x / pre - origine) / scala
                for x, (pre, origine, scala) in zip(v, parametri)]

    cov = dispersione_centrata([trasforma(v) for v in vettori],
                              len(vettori), _somma)
    soglia = 1e-10 * max(abs(v) for r in cov for v in r)
    L = fattore_cholesky(cov, soglia, sequenziale=True)
    return (trasforma, L, cov, parametri, soglia) if L is not None else None


def inversa_covarianza(vettori):
    """Inversa nelle unità originali, se rappresentabile.

    Il calcolo delle distanze non materializza questa inversa: usa
    la covarianza equilibrata e la sostituzione in avanti.
    """
    preparata = _prepara_mahalanobis(vettori)
    if preparata is None:
        return None
    _, _, cov, parametri, soglia = preparata
    inversa = gauss_jordan(cov, soglia)
    if inversa is None:
        return None
    risultato = [[((v / parametri[i][2]) / parametri[j][2])
                  / parametri[i][0] / parametri[j][0]
                  for j, v in enumerate(r)] for i, r in enumerate(inversa)]
    return risultato if all(math.isfinite(v) for r in risultato for v in r) else None


def _chiusura(v):
    if any(x < 0 for x in v):
        return None
    totale = _somma(v)
    return [x / totale for x in v] if totale > 0 else None


def _clr(v):
    return clr(v, _somma)


def _correlazione(a, b):
    return pearson_sequenziale(a, b, _somma, _prodotto_scalare)


def distanza_lcss(a, b):
    """LCSS con soglia 0.5 e normalizzazione sulla lunghezza minima."""
    return 1 - lunghezza_lcss(a, b, .5) / min(len(a), len(b))


def _uguali(a, b):
    # Number in JS rappresenta sia gli interi sia i float, ma non booleani.
    if type(a) in (float, int) and type(b) in (float, int):
        return a == b
    return type(a) is type(b) and a == b


def funzione_dissimilarita(misura, vettori):
    """Costruisce la dissimilarità sul blocco, o None se non calcolabile.

    Per Mahalanobis la covarianza equilibrata è fattorizzata una sola volta.
    Le convenzioni sui vettori nulli sono mantenute; per coseno e
    correlazione le soglie scelgono la strategia numerica, non il dominio.
    """
    preparata = _prepara_mahalanobis(vettori) if misura == "mahalanobis" else None
    if misura == "mahalanobis":
        if preparata is None:
            return None
        trasforma, L, _, _, _ = preparata

    def distanza(a, b):
        if misura in ("matching", "exact", "hamming"):
            return _somma(not _uguali(x, y) for x, y in zip(a, b)) / len(a)
        if misura == "jaccard":
            unione = sum(bool(x or y) for x, y in zip(a, b))
            intersezione = sum(bool(x and y) for x, y in zip(a, b))
            return 1 - intersezione / unione if unione else 0
        if misura == "mahalanobis":
            diff = [x - y for x, y in zip(trasforma(a), trasforma(b))]
            z = risolvi_triangolare_inferiore(L, diff, sequenziale=True)
            return math.sqrt(_prodotto_scalare(z, z))
        if misura in ("manhattan", "euclidean", "pointwise", "chebyshev", "minkowski"):
            scarti = [abs(x-y) for x, y in zip(a,b)]
            if misura == "manhattan":
                return _somma(scarti)
            if misura == "chebyshev":
                return max(scarti)
            if misura == "minkowski":
                return _somma(d ** 3 for d in scarti) ** (1 / 3)
            return math.sqrt(_somma(d ** 2 for d in scarti))
        if misura == "canberra":
            return _somma(abs(x-y)/(abs(x)+abs(y)) if abs(x)+abs(y) else 0
                          for x,y in zip(a,b))
        if misura == "braycurtis":
            if any(v < 0 for v in (*a, *b)):
                return None
            den = _somma(a) + _somma(b)
            return _somma(abs(x-y) for x,y in zip(a,b)) / den if den else 0
        if misura in ("hellinger", "jensen_shannon"):
            p, q = _chiusura(a), _chiusura(b)
            if p is None or q is None:
                return None
            if misura == "hellinger":
                return hellinger_demo(p, q, _somma)
            return math.sqrt(max(0, jensen_shannon_separata(p, q, _somma)))
        if misura == "aitchison":
            if any(v <= 0 for v in (*a, *b)):
                return None
            return math.sqrt(_somma((x-y)**2 for x,y in zip(_clr(a),_clr(b))))
        if misura == "cosine":
            r = coseno_sequenziale(a, b, _prodotto_scalare)
            return 1-max(-1,min(1,r)) if r is not None else None
        if misura == "correlation":
            r = _correlazione(a,b)
            return 1-max(-1,min(1,r)) if r is not None else None
        if misura == "dtw":
            return distanza_dtw(a,b)
        if misura == "lcss":
            return distanza_lcss(a,b)
        return None
    return distanza


def matrice_normalizzata(vettori, misura):
    """Matrice simmetrica con diagonale nulla, divisa per il massimo.

    Se una coppia distinta non ha valore finito, l'intera misura viene
    esclusa. Una matrice interamente nulla resta nulla.
    """
    if not vettori or not vettori[0] or any(len(v) != len(vettori[0]) for v in vettori):
        raise ValueError("Il blocco deve contenere vettori non vuoti della stessa dimensione.")
    try:
        distanza = funzione_dissimilarita(misura,vettori)
        if distanza is None:
            return None
        n = len(vettori)
        D = [[0.0]*n for _ in range(n)]
        massimo = 0.0
        for i in range(n):
            for j in range(i+1,n):
                valore = distanza(vettori[i],vettori[j])
                if valore is None or not math.isfinite(valore):
                    return None
                D[i][j] = D[j][i] = valore
                massimo = max(massimo,valore)
        # Aitchison su composizioni proporzionali può produrre residui
        # di arrotondamento: non amplificarli a 1 con la normalizzazione.
        if misura == "aitchison" and massimo <= 1e-12:
            return [[0.0]*n for _ in range(n)]
        return [[v/massimo for v in r] for r in D] if massimo > 0 else D
    except (OverflowError, ZeroDivisionError):
        return None


def percorso_atc(codice):
    """Scompone un codice ATC completo nei cinque livelli (non nei caratteri).
    Verifica la sintassi, non l'appartenenza a un'edizione del dizionario ATC.
    """
    import re
    if not isinstance(codice, str) or not re.fullmatch(r"[A-Z][0-9]{2}[A-Z]{2}[0-9]{2}", codice):
        raise ValueError("È richiesto un codice ATC completo di sette caratteri.")
    return [codice[0], codice[1:3], codice[3], codice[4], codice[5:7]]


def _prepara_gerarchia(percorsi, pesi=None):
    """Cammini radice-foglia di profondità comune; pesi positivi per livello."""
    if not isinstance(percorsi, (list, tuple)) or not percorsi or not isinstance(percorsi[0], (list, tuple)) or not percorsi[0]:
        raise ValueError("Occorrono percorsi gerarchici non vuoti.")
    h = len(percorsi[0])
    if any(not isinstance(p, (list, tuple)) or len(p) != h
           or any(not isinstance(v, str) or not v.strip() for v in p) for p in percorsi):
        raise ValueError("I percorsi devono avere la stessa profondità e livelli testuali non vuoti.")
    if pesi is None:
        pesi = [1] * h
    if not isinstance(pesi, (list, tuple)) or len(pesi) != h or any(not _finito(w) or w <= 0 for w in pesi):
        raise ValueError("Indicare un peso finito e strettamente positivo per ogni livello.")
    massimo = max(pesi)
    # Le distanze non dipendono dalla scala assoluta dei pesi.
    scalati = [w / massimo for w in pesi]
    if any(w == 0 for w in scalati):
        raise ValueError("Rapporto tra pesi troppo piccolo per la precisione numerica.")
    code = [0.0] * (h + 1)
    for i in range(h - 1, -1, -1):
        code[i] = code[i + 1] + scalati[i]
    normalizzati = [v / code[0] for v in code]
    if normalizzati[-2] == 0:
        raise ValueError("Rapporto tra pesi troppo piccolo per la precisione numerica.")
    return normalizzati


def _profondita_lca(a, b):
    l = 0
    for v, w in zip(a, b):
        if v != w:
            break
        l += 1
    return l


def distanza_gerarchica(a, b, pesi=None):
    """Rada normalizzata (eventualmente pesata) su foglie equi-profonde."""
    code = _prepara_gerarchia([a, b], pesi)
    return code[_profondita_lca(a, b)]


def matrice_gerarchica(percorsi, pesi=None, matching=False):
    """Normalizzazione teorica: non dividere ancora per il massimo osservato."""
    code = _prepara_gerarchia(percorsi, pesi)
    n = len(percorsi)
    D = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            l = _profondita_lca(percorsi[i], percorsi[j])
            D[i][j] = D[j][i] = float(l != len(percorsi[i])) if matching else code[l]
    return D


def matrice_categoriale(vettori, similarita):
    """Espande la tabella delle similarità tra categorie alle istanze."""
    if not isinstance(similarita,list) or any(len(v)!=1 or not isinstance(v[0],str) for v in vettori):
        raise ValueError("Configurazione categoriale non valida.")
    categorie = list(dict.fromkeys(v[0] for v in vettori))
    indice = {c:i for i,c in enumerate(categorie)}
    D = [[0.0 if i==j else None for j in range(len(categorie))] for i in range(len(categorie))]
    for confronto in similarita:
        i,j = indice.get(confronto.get("a")),indice.get(confronto.get("b"))
        s = confronto.get("s")
        if i is None or j is None or i==j or D[i][j] is not None or not _finito(s) or not 0<=s<=1:
            raise ValueError("Confronto categoriale non valido o duplicato.")
        D[i][j] = D[j][i] = 1-s
    if any(v is None for r in D for v in r):
        raise ValueError("Completa tutti i confronti tra categorie.")
    return [[D[indice[a[0]]][indice[b[0]]] for b in vettori] for a in vettori]


def chiave_coppia(a, b):
    """Identificatori interi delle istanze, ordinati come nel trainer."""
    return f"{min(a,b)}:{max(a,b)}"


def vincoli_coerenti(risposte):
    """Due disuguaglianze per tripletta; elimina conflitti diretti.

    Non elimina cicli di lunghezza maggiore di due e non deduplica
    risposte ripetute: entrambe sono convenzioni del trainer originale.
    """
    vincoli = []
    for risposta in risposte:
        a,b = risposta["chosen"]
        c = risposta["excluded"]
        scelta = chiave_coppia(a,b)
        for alternativa in (chiave_coppia(a,c), chiave_coppia(b,c)):
            vincoli.append({"left":scelta,"right":alternativa,"answer":risposta})
    direzioni = {(v["left"],v["right"]) for v in vincoli}
    conservati = [v for v in vincoli if (v["right"],v["left"]) not in direzioni]
    return {"retained":conservati,"removed":len(vincoli)-len(conservati)}


# Ricerca delle configurazioni e aggregazione finale.
# Queste etichette riproducono il contratto del trainer JS.
ETICHETTE = {
    "manhattan": "Manhattan", "euclidean": "Euclidea", "chebyshev": "Chebyshev",
    "minkowski": "Minkowski (p = 3)", "mahalanobis": "Mahalanobis",
    "canberra": "Canberra", "braycurtis": "Bray–Curtis",
    "hellinger": "Hellinger", "jensen_shannon": "Jensen–Shannon",
    "aitchison": "Aitchison", "cosine": "Coseno", "correlation": "Correlazione",
    "pointwise": "Punto per punto", "dtw": "DTW", "lcss": "LCSS",
    "hamming": "Hamming", "jaccard": "Jaccard",
    "custom_category": "Similarità personalizzata", "custom_block": "Dissimilarità del blocco",
    "matching": "Matching", "ordinal_steps": "Livelli ordinati",
    "exact": "Confronto esatto", "hamming_string": "Hamming",
    "levenshtein": "Levenshtein", "damerau_levenshtein": "Damerau–Levenshtein",
    "gower": "Gower",
    "hierarchy_rada": "Rada normalizzata",
    "hierarchy_rada_weighted": "Rada pesata normalizzata",
    "hierarchy_matching": "Matching dei percorsi",
}
TOLLERANZA = 1e-12
SOGLIA_CONFIGURAZIONI = 256


def parametri_riscalamento(valori, metodo):
    """Restituisce centro e divisore del riscalamento dei dataset demo.

    Deviazione standard della popolazione (divisore n), IQR interpolato,
    nessuna traslazione per max-abs. Somma sequenziale come nel trainer JS.
    """
    if not valori or any(not _finito(v) for v in valori):
        raise ValueError("Il riscalamento richiede valori numerici finiti non vuoti.")
    if metodo == "none":
        return 0.0, 1.0
    if metodo == "zscore":
        return media_dev_std(valori, somma=_somma)
    if metodo == "maxabs":
        return 0.0, max(map(abs,valori))
    if metodo == "minmax":
        minimo = min(valori)
        return minimo, max(valori)-minimo
    if metodo == "robust":
        ordinati = sorted(valori)
        return quantile_lineare(ordinati,.5), quantile_lineare(ordinati,.75)-quantile_lineare(ordinati,.25)
    raise ValueError("Metodo di riscalamento non riconosciuto.")


def statistiche_riscalamento(valori):
    """Parametri numerici usati per visualizzare i cinque metodi di riscalamento."""
    media, sigma = parametri_riscalamento(valori,"zscore")
    mediana, iqr = parametri_riscalamento(valori,"robust")
    return {"media": media, "sigma": sigma, "mediana": mediana, "iqr": iqr,
            "minimo": min(valori), "massimo": max(valori),
            "massimoAssoluto": max(map(abs,valori))}


def statistiche_riscalamento_json(colonne_json):
    """Interfaccia per la tabella dei parametri, indipendente dall'apprendimento."""
    import json
    try:
        colonne = json.loads(colonne_json)
        risultato = {k: statistiche_riscalamento(v) for k,v in colonne.items()}
        return json.dumps({"ok": True,"risultato": risultato},allow_nan=False)
    except (ValueError,TypeError,AttributeError,OverflowError) as errore:
        return json.dumps({"ok": False,"errore":str(errore)})


def riscala_colonna(valori, metodo):
    centro, divisore = parametri_riscalamento(valori,metodo)
    if metodo == "none":
        return list(valori)
    risultato = [(v-centro)/divisore if divisore else 0.0 for v in valori]
    if any(not _finito(v) for v in risultato):
        raise ValueError("Riscalamento non finito.")
    return risultato


def riscala_vettori(vettori, metodo):
    """Riscala separatamente ogni colonna, mantenendo ordine di righe e colonne."""
    if not vettori or not vettori[0] or any(len(v)!=len(vettori[0]) for v in vettori):
        raise ValueError("Il blocco da riscalare deve essere rettangolare e non vuoto.")
    return [list(riga) for riga in zip(*(riscala_colonna(list(c),metodo) for c in zip(*vettori)))]


def matrice_blocco_misto(vettori, componenti):
    """Media aritmetica delle dissimilarità per colonna nel dataset prodotti.

    Colonne numeriche: scarto assoluto dopo riscalamento, normalizzato
    per il massimo. Colonne categoriali: matching oppure 1-s(a,b).
    Non si normalizza ulteriormente la media del blocco.
    """
    if not vettori or not componenti or any(len(v)!=len(componenti) for v in vettori):
        raise ValueError("Componenti del blocco misto non compatibili con i vettori.")
    matrici = []
    for j, componente in enumerate(componenti):
        colonna = [[v[j]] for v in vettori]
        tipo = componente["type"]
        if tipo == "numeric":
            colonna = riscala_vettori(colonna,componente["scaling"])
            D = matrice_normalizzata(colonna,"manhattan")
        elif tipo == "categorical":
            if "categorySimilarities" in componente:
                D = matrice_categoriale(colonna,componente["categorySimilarities"])
            else:
                if any(not isinstance(v[0],str) for v in colonna):
                    raise ValueError("La componente categoriale richiede stringhe.")
                D = matrice_normalizzata(colonna,"matching")
        else:
            raise ValueError("Tipo di componente del blocco non riconosciuto.")
        if D is None:
            raise ValueError("Dissimilarità di una componente del blocco non calcolabile.")
        matrici.append(D)
    n = len(vettori)
    return [[_somma(M[i][j] for M in matrici)/len(matrici)
             for j in range(n)] for i in range(n)]


def rango_dispersione_pieno(vettori):
    """Ammissibilità numerica: stesso test di Mahalanobis del trainer."""
    return _prepara_mahalanobis(vettori) is not None


def filtra_misure_demo(vettori, misure, dimensione, binario=False):
    """Filtro preliminare dei dataset demo, prima del riscalamento.

    Mantiene l'ordine delle candidate semantiche. Il trainer verifica
    separatamente se la dissimilarità è calcolabile sui dati trasformati.
    """
    if misure and all(m in ("hierarchy_rada", "hierarchy_rada_weighted", "hierarchy_matching") for m in misure):
        _prepara_gerarchia(vettori)
        if type(dimensione) is not int or dimensione != len(vettori[0]):
            raise ValueError("Dimensione della gerarchia non valida.")
        return list(misure)
    if type(dimensione) is not int or dimensione < 1 or any(
            len(v)!=dimensione or any(not _finito(x) for x in v) for v in vettori):
        raise ValueError("Vettori del blocco non validi.")
    if binario:
        return list(misure)
    escluse = set()
    if dimensione == 1:
        escluse.update(("chebyshev","minkowski","mahalanobis"))
    if any(x<0 for v in vettori for x in v):
        escluse.update(("canberra","braycurtis","hellinger","jensen_shannon","aitchison"))
    if any(x<=0 for v in vettori for x in v):
        escluse.add("aitchison")
    if dimensione>1 and "mahalanobis" in misure and not rango_dispersione_pieno(vettori):
        escluse.add("mahalanobis")
    if any(all(x==0 for x in v) for v in vettori):
        escluse.add("cosine")
    if any(all(x==v[0] for x in v) for v in vettori):
        escluse.add("correlation")
    return [m for m in misure if m not in escluse]


def ammissibilita_demo_json(payload):
    """Valuta insieme tutti i blocchi senza modificare i dati originali."""
    import json
    try:
        richieste = json.loads(payload)
        risultato = [filtra_misure_demo(b["vectors"],b["candidateMeasures"],
                     b["dimension"],b.get("binary",False)) for b in richieste]
        return json.dumps({"ok":True,"risultato":risultato},allow_nan=False)
    except (ValueError,TypeError,KeyError,OverflowError) as errore:
        return json.dumps({"ok":False,"errore":str(errore)})


def _prepara_blocchi(blocchi, n):
    gruppi = []
    for blocco in blocchi:
        vettori = blocco["vectors"]
        misure = list(blocco["candidateMeasures"])
        gerarchico = any(m.startswith("hierarchy_") for m in misure)
        if gerarchico and (not all(m in ("hierarchy_rada", "hierarchy_rada_weighted", "hierarchy_matching") for m in misure) or "productAbsence" in blocco):
            raise ValueError("Un blocco gerarchico richiede soltanto misure gerarchiche.")
        if "scaling" in blocco:
            if gerarchico and blocco["scaling"] != "none":
                raise ValueError("I livelli gerarchici non devono essere riscalati.")
            if not gerarchico:
                vettori = riscala_vettori(vettori,blocco["scaling"])
        # Nei prodotti le misure di abbondanza sono offerte solo se
        # lo zero è un'assenza possibile e i valori riscalati sono non negativi.
        if "productAbsence" in blocco:
            if any(len(v)!=1 for v in vettori) or blocco["productAbsence"] not in ("yes","no","unsure"):
                raise ValueError("Configurazione della quantità dei prodotti non valida.")
            if blocco["productAbsence"] in ("yes","unsure") and all(v[0]>=0 for v in vettori):
                for misura in ("canberra","braycurtis"):
                    if misura not in misure:
                        misure.append(misura)
        opzioni = []
        for misura in misure:
            if misura in ("hierarchy_rada", "hierarchy_rada_weighted", "hierarchy_matching"):
                if misura == "hierarchy_rada_weighted" and blocco.get("hierarchyWeights") is None:
                    raise ValueError("La Rada pesata richiede i pesi per livello.")
                matrice = matrice_gerarchica(vettori, blocco["hierarchyWeights"] if misura == "hierarchy_rada_weighted" else None, matching=misura == "hierarchy_matching")
            elif misura == "custom_category":
                matrice = matrice_categoriale(vettori, blocco.get("categorySimilarities"))
            elif misura == "custom_block":
                matrice = (matrice_blocco_misto(vettori,blocco["components"])
                           if "components" in blocco else blocco.get("precomputedMatrix"))
            else:
                matrice = matrice_normalizzata(vettori, misura)
            if matrice is None:
                continue
            if len(matrice) != n or any(len(r) != n for r in matrice):
                raise ValueError("Dimensione della matrice del blocco non valida.")
            if any(not _finito(v) or not 0 <= v <= 1 for r in matrice for v in r):
                raise ValueError("La matrice del blocco deve avere valori finiti in [0,1].")
            opzioni.append({"measure": misura, "matrix": matrice})
        if not opzioni:
            raise ValueError('Nessuna misura calcolabile per il blocco “' + blocco["label"] + '”.')
        gruppi.append(opzioni)
    return gruppi


def _indici_coppia(chiave, indici):
    a, b = map(int, chiave.split(":"))
    return indici[a], indici[b]


def cerca_configurazione(gruppi, vincoli, indici, gamma=GAMMA, lambda_=LAMBDA, profilo=None):
    """Una misura per blocco, con ottimizzazione dei pesi per ogni scelta.

    Ricerca esaustiva fino a 256 configurazioni; oltre quella soglia,
    ricerca coordinata con al massimo sei partenze e otto passate,
    esattamente come nel trainer JS. Il criterio di miglioramento
    usa tolleranza 1e-12. Due cache distinte evitano di rivalutare
    configurazioni e di risolvere problemi sui pesi con delta identici.
    Nessuna approssimazione o arrotondamento nella chiave.
    """
    from itertools import product
    dimensione = len(gruppi)
    dimensioni = [len(g) for g in gruppi]
    totale = math.prod(dimensioni)
    coppie = [(*_indici_coppia(v["left"], indici),
               *_indici_coppia(v["right"], indici)) for v in vincoli]
    # Precalcola delta per ciascuna misura e vincolo, indipendente dai pesi.
    colonne = [[tuple(
        opt["matrix"][a][b] - opt["matrix"][c][d]
        for a,b,c,d in coppie) for opt in gruppo] for gruppo in gruppi]
    cache = {}
    cache_pesi = {}

    def valuta(scelta):
        scelta = tuple(scelta)
        if scelta not in cache:
            # La loss e l'intero metodo di ottimizzazione dipendono solo
            # da delta, gamma e lambda (gli ultimi due sono fissi qui).
            # Non si identificano le matrici: possono differire su coppie
            # non osservate. Si mantiene la scelta originale per i ranghi.
            firma = tuple(colonne[r][j] for r,j in enumerate(scelta))
            if firma not in cache_pesi:
                deltas = list(zip(*firma))
                cache_pesi[firma] = ottimizza_pesi(deltas, dimensione, gamma, lambda_)
            cache[scelta] = {"choice": scelta, **cache_pesi[firma]}
        return cache[scelta]

    migliore = None
    if totale <= SOGLIA_CONFIGURAZIONI:
        for scelta in product(*(range(d) for d in dimensioni)):
            risultato = valuta(scelta)
            if migliore is None or risultato["objective"] < migliore["objective"] - TOLLERANZA:
                migliore = risultato
    else:
        for seed in range(min(6, max(dimensioni))):
            corrente = valuta([seed % d for d in dimensioni])
            for _ in range(8):
                migliorato = False
                for r, d in enumerate(dimensioni):
                    locale = corrente
                    for j in range(d):
                        if j == corrente["choice"][r]:
                            continue
                        scelta = list(corrente["choice"])
                        scelta[r] = j
                        risultato = valuta(scelta)
                        if risultato["objective"] < locale["objective"] - TOLLERANZA:
                            locale = risultato
                    if locale is not corrente:
                        corrente = locale
                        migliorato = True
                if not migliorato:
                    break
            if migliore is None or corrente["objective"] < migliore["objective"] - TOLLERANZA:
                migliore = corrente
    if profilo is not None:
        profilo.update({"configurazioni_valutate": len(cache),
                        "ottimizzazioni_eseguite": len(cache_pesi),
                        "ottimizzazioni_riutilizzate": len(cache)-len(cache_pesi)})
    return migliore, totale


def matrice_aggregata(matrici, pesi):
    """D(i,j) = sum_r w_r D_r(i,j), con matrici già normalizzate."""
    n = len(matrici[0])
    D = [[0.0] * n for _ in range(n)]
    # Accumula nello stesso ordine dei blocchi, senza ricreare zip a ogni cella.
    for w, M in zip(pesi, matrici):
        for riga, valori in zip(D, M):
            for j, v in enumerate(valori):
                riga[j] += w * v
    return D


def matrice_ranghi(matrice, identificatori):
    """Ranghi ordinali da 1 a n; l'istanza di riferimento è sempre prima.

    Le altre istanze sono ordinate per dissimilarità crescente e, a parità
    esatta, per identificatore numerico. La chiave lessicografica evita
    confronti non transitivi introdotti da una tolleranza a coppie.
    """
    n = len(identificatori)
    risultato = []
    for i, riga in enumerate(matrice):
        ordine = sorted(range(n), key=lambda j: (
            j != i, riga[j], identificatori[j]
        ))
        ranghi = [0]*n
        for rango,j in enumerate(ordine,start=1):
            ranghi[j] = rango
        risultato.append(ranghi)
    return risultato


def apprendi(configurazione: dict, profilo=None) -> dict:
    """Apprende una dissimilarità dai confronti tra tre istanze.

    Input e output replicano il contratto del trainer dei tre dataset.
    Non contiene logica di visualizzazione.
    """
    t0 = perf_counter()
    ids = configurazione["rowIds"]
    blocchi = configurazione["blocks"]
    risposte = configurazione["answers"]
    gamma = configurazione.get("gamma", GAMMA)
    lambda_ = configurazione.get("lambda", LAMBDA)
    if not risposte:
        raise ValueError("Non ci sono scelte da utilizzare.")
    if not ids or any(type(i) is not int or i < 0 for i in ids) or len(set(ids)) != len(ids):
        raise ValueError("Gli identificatori devono essere interi non negativi e univoci.")
    _valida_problema([],len(blocchi),gamma,lambda_)
    indici = {v:i for i,v in enumerate(ids)}
    for r in risposte:
        a,b = r["chosen"]
        c = r["excluded"]
        if len({a,b,c}) != 3 or any(v not in indici for v in (a,b,c)):
            raise ValueError("Ogni confronto deve coinvolgere tre istanze distinte del dataset.")
    vincoli = vincoli_coerenti(risposte)
    if not vincoli["retained"]:
        raise ValueError("Le scelte producono soltanto disuguaglianze contraddittorie.")
    t1 = perf_counter()
    gruppi = _prepara_blocchi(blocchi,len(ids))
    t2 = perf_counter()
    migliore, totale = cerca_configurazione(gruppi,vincoli["retained"],indici,gamma,lambda_,profilo)
    t3 = perf_counter()
    scelta = [gruppi[r][j] for r,j in enumerate(migliore["choice"])]
    pesi = migliore["weights"]
    D = matrice_aggregata([o["matrix"] for o in scelta],pesi)
    t4 = perf_counter()
    rispettate = 0
    for risposta in risposte:
        a,b = (indici[v] for v in risposta["chosen"])
        c = indici[risposta["excluded"]]
        if D[a][b] <= D[a][c] + TOLLERANZA and D[a][b] <= D[b][c] + TOLLERANZA:
            rispettate += 1
    ranghi = matrice_ranghi(D,ids)
    t5 = perf_counter()
    if profilo is not None:
        profilo.update({
            "validazione_ms": (t1-t0)*1000,
            "matrici_ms": (t2-t1)*1000,
            "ottimizzazione_ms": (t3-t2)*1000,
            "aggregazione_ms": (t4-t3)*1000,
            "ranghi_e_scelte_ms": (t5-t4)*1000,
            "totale_ms": (t5-t0)*1000,
            "istanze": len(ids),
            "blocchi": len(blocchi),
            "matrici_candidate": sum(len(g) for g in gruppi),
            "configurazioni": totale,
        })
    return {
        "blocks": [{"id": blocco["id"], "label": blocco["label"],
                    "measure": opt["measure"],
                    "measureLabel": ETICHETTE.get(opt["measure"],opt["measure"]),
                    "weight": peso}
                   for blocco,opt,peso in zip(blocchi,scelta,pesi)],
        "respected": rispettate, "total": len(risposte),
        "rate": rispettate / len(risposte), "objective": migliore["objective"],
        "configurations": totale,
        "searchStrategy": "exhaustive" if totale <= SOGLIA_CONFIGURAZIONI else "coordinate_multistart",
        "constraintsUsed": len(vincoli["retained"]),
        "contradictoryConstraintsRemoved": vincoli["removed"],
        "rowIds": list(ids), "rankMatrix": ranghi,
    }


def apprendi_json(configurazione_json: str) -> str:
    """Interfaccia JSON predisposta per Pyodide."""
    import json
    try:
        profilo = {}
        risultato = apprendi(json.loads(configurazione_json), profilo)
        return json.dumps({"ok": True, "risultato": risultato, "profilo": profilo}, allow_nan=False)
    except (ValueError, KeyError, TypeError, IndexError, OverflowError) as errore:
        return json.dumps({"ok": False, "errore": str(errore)})
