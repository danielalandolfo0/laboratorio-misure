"""Nucleo matematico dell'apprendimento della dissimilarità.

Prima fase: loss e ottimizzazione dei pesi, a parità di modello e
algoritmo con js/metric-learning.js. Non contiene logica di interfaccia.
"""
import math
from collections.abc import Sequence

GAMMA = 0.05
LAMBDA = 0.01
ITERAZIONI = 1800
PASSO_INIZIALE = 0.18


def _somma(valori):
    # Somma sequenziale come Array.reduce in JS, anche su Python >= 3.12.
    totale = 0.0
    for v in valori:
        totale += v
    return totale


def _prodotto_scalare(a, b):
    return _somma(x * y for x, y in zip(a, b))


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
    pesi = [1 / dimensione] * dimensione
    migliori = pesi[:]
    minimo = _obiettivo(pesi, deltas, gamma, lambda_)
    for t in range(ITERAZIONI):
        gradiente = _sottogradiente(pesi, deltas, gamma, lambda_)
        passo = PASSO_INIZIALE / math.sqrt(t + 1)
        pesi = proiezione_simplesso([w - passo * g for w, g in zip(pesi, gradiente)])
        valore = _obiettivo(pesi, deltas, gamma, lambda_)
        if valore < minimo:
            minimo = valore
            migliori = pesi[:]
    return {"weights": migliori, "objective": minimo}


# Matrici candidate dell'apprendimento. Le convenzioni qui sono quelle
# del trainer JS, non necessariamente quelle del calcolatore elementare.
def _inversa(matrice):
    """Gauss-Jordan con pivot parziale e soglia assoluta 1e-10."""
    n = len(matrice)
    lavoro = [list(riga) + [float(i == j) for j in range(n)]
              for i, riga in enumerate(matrice)]
    for colonna in range(n):
        pivot = max(range(colonna, n), key=lambda i: abs(lavoro[i][colonna]))
        if abs(lavoro[pivot][colonna]) < 1e-10:
            return None
        lavoro[colonna], lavoro[pivot] = lavoro[pivot], lavoro[colonna]
        divisore = lavoro[colonna][colonna]
        lavoro[colonna] = [v / divisore for v in lavoro[colonna]]
        for i in range(n):
            if i != colonna:
                fattore = lavoro[i][colonna]
                lavoro[i] = [v - fattore * u for v, u in zip(lavoro[i], lavoro[colonna])]
    return [r[n:] for r in lavoro]


def inversa_covarianza(vettori):
    """Covarianza empirica con divisore n (non n-1), come nel trainer."""
    n, p = len(vettori), len(vettori[0])
    if n <= p:
        return None
    medie = [_somma(r[j] for r in vettori) / n for j in range(p)]
    cov = [[_somma((r[i] - medie[i]) * (r[j] - medie[j]) for r in vettori) / n
            for j in range(p)] for i in range(p)]
    return _inversa(cov)


def _chiusura(v):
    if any(x < 0 for x in v):
        return None
    totale = _somma(v)
    return [x / totale for x in v] if totale > 0 else None


def _clr(v):
    logaritmi = [math.log(x) for x in v]
    media = _somma(logaritmi) / len(v)
    return [x - media for x in logaritmi]


def _correlazione(a, b):
    ma, mb = _somma(a) / len(a), _somma(b) / len(b)
    x, y = [v - ma for v in a], [v - mb for v in b]
    den = math.sqrt(_prodotto_scalare(x, x) * _prodotto_scalare(y, y))
    return _prodotto_scalare(x, y) / den if den > 1e-12 else None


def distanza_dtw(a, b):
    """DTW con costo locale assoluto, divisa per len(a)+len(b)."""
    n, m = len(a), len(b)
    D = [[math.inf] * (m + 1) for _ in range(n + 1)]
    D[0][0] = 0.0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            D[i][j] = abs(a[i-1] - b[j-1]) + min(D[i-1][j], D[i][j-1], D[i-1][j-1])
    return D[n][m] / (n + m)


def distanza_lcss(a, b):
    """LCSS con soglia 0.5 e normalizzazione sulla lunghezza minima."""
    n, m = len(a), len(b)
    D = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            D[i][j] = (D[i-1][j-1] + 1 if abs(a[i-1] - b[j-1]) <= .5
                       else max(D[i-1][j], D[i][j-1]))
    return 1 - D[n][m] / min(n, m)


def _uguali(a, b):
    # Number in JS rappresenta sia gli interi sia i float, ma non booleani.
    if type(a) in (float, int) and type(b) in (float, int):
        return a == b
    return type(a) is type(b) and a == b


def funzione_dissimilarita(misura, vettori):
    """Costruisce la dissimilarità sul blocco, o None se non calcolabile.

    Per Mahalanobis l'inversa è stimata una sola volta sull'intero blocco.
    Le soglie numeriche e le convenzioni sui vettori nulli sono mantenute
    identiche al trainer originario.
    """
    inversa = inversa_covarianza(vettori) if misura == "mahalanobis" else None
    if misura == "mahalanobis" and inversa is None:
        return None

    def distanza(a, b):
        if misura in ("matching", "exact", "hamming"):
            return _somma(not _uguali(x, y) for x, y in zip(a, b)) / len(a)
        if misura == "jaccard":
            unione = sum(bool(x or y) for x, y in zip(a, b))
            intersezione = sum(bool(x and y) for x, y in zip(a, b))
            return 1 - intersezione / unione if unione else 0
        if misura == "mahalanobis":
            diff = [x - y for x, y in zip(a, b)]
            trasformato = [_prodotto_scalare(r, diff) for r in inversa]
            return math.sqrt(max(0, _prodotto_scalare(diff, trasformato)))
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
                return math.sqrt(_somma((math.sqrt(x)-math.sqrt(y))**2 for x,y in zip(p,q))) / math.sqrt(2)
            medio = [(x+y)/2 for x,y in zip(p,q)]
            def kl(x, y):
                return _somma(v * math.log(v/u) if v > 0 else 0 for v,u in zip(x,y))
            return math.sqrt(max(0, (kl(p, medio)+kl(q, medio))/2))
        if misura == "aitchison":
            if any(v <= 0 for v in (*a, *b)):
                return None
            return math.sqrt(_somma((x-y)**2 for x,y in zip(_clr(a),_clr(b))))
        if misura == "cosine":
            den = math.sqrt(_prodotto_scalare(a,a)*_prodotto_scalare(b,b))
            return 1-max(-1,min(1,_prodotto_scalare(a,b)/den)) if den > 1e-12 else None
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
        return [[v/massimo for v in r] for r in D] if massimo > 0 else D
    except (OverflowError, ZeroDivisionError):
        return None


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
