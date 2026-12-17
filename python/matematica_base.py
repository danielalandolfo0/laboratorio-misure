"""Primitive matematiche condivise da CSV, calcolatore e apprendimento.

Nessuna dipendenza dal browser o dalle convenzioni di interfaccia.
Le politiche sui mancanti, le validazioni di dominio e le normalizzazioni
delle dissimilarità restano nei moduli chiamanti.
"""
import math


def quantile_lineare(ordinati, p):
    """Quantile interpolato alla posizione (n-1)p, per dati già ordinati.

    Restituisce None per la sequenza vuota. Si assume 0 <= p <= 1.
    """
    if not ordinati:
        return None
    posizione = (len(ordinati)-1)*p
    i, j = math.floor(posizione), math.ceil(posizione)
    if i == j:
        return ordinati[i]
    return ordinati[i] + (ordinati[j]-ordinati[i])*(posizione-i)


def media_dev_std(valori, somma=sum):
    """Media e deviazione standard con divisore n, su dati non vuoti.

    L'operatore di somma è esplicito: il motore demo conserva la somma
    sequenziale JS, mentre il CSV conserva il comportamento di sum.
    """
    media = somma(valori)/len(valori)
    varianza = somma((v-media)**2 for v in valori)/len(valori)
    return media, math.sqrt(varianza)


def ranghi_medi(vettore):
    """Ranghi crescenti a partire da 1, con rango medio per pari merito."""
    ordinati = sorted(range(len(vettore)),key=vettore.__getitem__)
    ranghi = [0.0]*len(vettore)
    i = 0
    while i < len(ordinati):
        h = i+1
        while h < len(ordinati) and vettore[ordinati[h]] == vettore[ordinati[i]]:
            h += 1
        rango = (i+1+h)/2
        for k in range(i,h):
            ranghi[ordinati[k]] = rango
        i = h
    return ranghi


def norma_pesata_logaritmica(scarti, q, pesi):
    """Norma di Minkowski pesata, senza normalizzazione dei pesi.

    Presuppone q >= 1, pesi finiti positivi e scarti non negativi.
    Restituisce inf se la norma non è rappresentabile. I chiamanti
    decidono come gestire il valore non finito.
    """
    massimo = max(scarti, default=0.0)
    if massimo == 0:
        return 0.0
    if not math.isfinite(massimo):
        return math.inf
    log_massimo = math.log(massimo)
    log_termini = [
        math.log(w) + q * (math.log(d) - log_massimo)
        for w, d in zip(pesi, scarti) if d > 0
    ]
    riferimento = max(log_termini)
    log_somma = riferimento + math.log(
        math.fsum(math.exp(t - riferimento) for t in log_termini)
    )
    try:
        return math.exp(log_massimo + log_somma / q)
    except OverflowError:
        return math.inf


def contributi_canberra(x, y):
    """Termini della Canberra, con 0/0 posto a zero.

    Riscalamento per coordinata per evitare overflow del denominatore.
    """
    termini = []
    for a, b in zip(x, y):
        scala = max(abs(a), abs(b))
        if scala == 0:
            termini.append(0.0)
        else:
            aa, bb = a / scala, b / scala
            termini.append(abs(aa-bb)/(abs(aa)+abs(bb)))
    return termini


def rapporto_bray_curtis(x, y):
    """Rapporto stabile per coordinate non negative.

    None rappresenta il doppio zero; il chiamante decide la convenzione.
    """
    scala = max((max(abs(a), abs(b)) for a,b in zip(x,y)), default=0.0)
    if scala == 0:
        return None
    numeratore = math.fsum(abs(a/scala-b/scala) for a,b in zip(x,y))
    denominatore = math.fsum(a/scala+b/scala for a,b in zip(x,y))
    if denominatore == 0:
        raise ValueError("Il denominatore di Bray–Curtis non è positivo.")
    return numeratore/denominatore


def discordanza_simboli(a,b):
    """Indicatori di discordanza per sequenze già validate."""
    return [x != y for x,y in zip(a,b)]


def levenshtein(a,b, *, matrice=False):
    """Edit a costi unitari: matrice dei prefissi oppure solo distanza.

    Quando serve il solo valore, conserva due righe: memoria O(len(b)).
    La ricorrenza è la stessa per entrambe le modalità.
    """
    precedente = list(range(len(b)+1))
    D = [precedente] if matrice else None
    for i,x in enumerate(a,1):
        corrente = [i]
        for j,y in enumerate(b,1):
            corrente.append(min(precedente[j]+1, corrente[-1]+1,
                                precedente[j-1]+(x!=y)))
        if matrice:
            D.append(corrente)
        precedente = corrente
    return D if matrice else precedente[-1]


def damerau_levenshtein(a,b, *, matrice=False):
    """Damerau–Levenshtein completa (non OSA), costi unitari.

    La matrice con sentinelle serve anche per il solo valore. Soltanto
    il calcolatore richiede la copia senza sentinelle per visualizzarla.
    """
    n,m = len(a),len(b)
    infinito = n+m
    H = [[0]*(m+2) for _ in range(n+2)]
    H[0][0] = infinito
    for i in range(n+1):
        H[i+1][0],H[i+1][1] = infinito,i
    for j in range(m+1):
        H[0][j+1],H[1][j+1] = infinito,j
    ultima_riga = {}
    for i in range(1,n+1):
        ultima_colonna = 0
        for j in range(1,m+1):
            i1,j1 = ultima_riga.get(b[j-1],0),ultima_colonna
            costo = int(a[i-1]!=b[j-1])
            if costo == 0:
                ultima_colonna = j
            H[i+1][j+1] = min(H[i][j]+costo,H[i+1][j]+1,H[i][j+1]+1,
                              H[i1][j1]+(i-i1-1)+1+(j-j1-1))
        ultima_riga[a[i-1]] = i
    valore = H[n+1][m+1]
    return {"valore":valore,"matrice":[r[1:] for r in H[1:]]} if matrice else valore


def kendall_conteggi(x,y):
    """Conteggi C, D, Tx, Ty; esclude i pari merito congiunti.

    Il confronto diretto degli ordini evita underflow e overflow
    del prodotto degli scarti.
    """
    C = D = Tx = Ty = 0
    for i in range(len(x)-1):
        for j in range(i+1,len(x)):
            sx = (x[i]>x[j])-(x[i]<x[j])
            sy = (y[i]>y[j])-(y[i]<y[j])
            if sx == sy == 0:
                continue
            if sx == 0:
                Tx += 1
            elif sy == 0:
                Ty += 1
            elif sx == sy:
                C += 1
            else:
                D += 1
    return C,D,Tx,Ty


def kendall_da_conteggi(C,D,Tx,Ty):
    """Tau-b; None se il denominatore è nullo."""
    denominatore = math.sqrt((C+D+Tx)*(C+D+Ty))
    return max(-1.0,min(1.0,(C-D)/denominatore)) if denominatore else None


def coseno_stabile(x, y):
    """Normalizza le direzioni prima del prodotto scalare."""
    sx, sy = max(map(abs, x)), max(map(abs, y))
    if sx == 0 or sy == 0:
        return None
    a, b = [v / sx for v in x], [v / sy for v in y]
    na, nb = math.hypot(*a), math.hypot(*b)
    valore = math.fsum((u / na) * (v / nb) for u, v in zip(a, b))
    return max(-1.0, min(1.0, valore))


def centra_stabile(vettore):
    """Profilo centrato, a meno di un fattore strettamente positivo."""
    origine = vettore[0]
    scarti = [v - origine for v in vettore]
    # Evita overflow nella sottrazione di coordinate di segno opposto.
    if any(not math.isfinite(v) for v in scarti):
        scala = max(map(abs, vettore))
        scarti = [v / scala - origine / scala for v in vettore]
    scala = max(map(abs, scarti))
    if scala == 0:
        return scarti
    scarti = [v / scala for v in scarti]
    media = math.fsum(scarti) / len(scarti)
    return [v - media for v in scarti]


def coefficiente_pearson(x, y):
    """Pearson come coseno dei profili centrati; None se costanti."""
    return coseno_stabile(centra_stabile(x), centra_stabile(y))


def centra_diretto(vettore, somma=sum):
    """Centratura aritmetica, con strategia di somma esplicita."""
    media = somma(vettore) / len(vettore)
    return [v - media for v in vettore]


def _coseno_sequenziale_riscalato(x, y, prodotto_scalare):
    """Normalizza le scale prima dei prodotti, con somme sequenziali."""
    sx, sy = max(map(abs, x)), max(map(abs, y))
    if sx == 0 or sy == 0:
        return None
    a, b = [v / sx for v in x], [v / sy for v in y]
    den = math.sqrt(prodotto_scalare(a, a) * prodotto_scalare(b, b))
    return prodotto_scalare(a, b) / den


def coseno_sequenziale(x, y, prodotto_scalare):
    """Calcolo demo: formula storica se sicura, riscalamento altrimenti.

    La soglia 1e-12 seleziona il metodo numerico, non l'ammissibilità.
    Un vettore nullo resta l'unica causa matematica di indefinitezza.
    """
    den = math.sqrt(prodotto_scalare(x, x) * prodotto_scalare(y, y))
    if math.isfinite(den) and den > 1e-12:
        valore = prodotto_scalare(x, y) / den
        if math.isfinite(valore):
            return valore
    return _coseno_sequenziale_riscalato(x, y, prodotto_scalare)


def _centra_sequenziale_riscalato(v, somma):
    origine = v[0]
    scarti = [x - origine for x in v]
    if any(not math.isfinite(x) for x in scarti):
        scala = max(map(abs, v))
        scarti = [x / scala - origine / scala for x in v]
    scala = max(map(abs, scarti))
    if scala == 0:
        return scarti
    return centra_diretto([x / scala for x in scarti], somma)


def pearson_sequenziale(x, y, somma, prodotto_scalare):
    """Conserva la formula storica nel regime ordinario.

    Per profili quasi costanti rispetto alla scala, o denominatore
    piccolo/non finito, centra dopo traslazione e riscalamento.
    """
    if all(v == x[0] for v in x) or all(v == y[0] for v in y):
        return None
    a, b = centra_diretto(x, somma), centra_diretto(y, somma)
    den = math.sqrt(prodotto_scalare(a, a) * prodotto_scalare(b, b))
    if (math.isfinite(den) and den > 1e-12
            and max(map(abs, a)) > 1e-6 * max(map(abs, x))
            and max(map(abs, b)) > 1e-6 * max(map(abs, y))):
        valore = prodotto_scalare(a, b) / den
        if math.isfinite(valore):
            return valore
    return _coseno_sequenziale_riscalato(
        _centra_sequenziale_riscalato(x, somma),
        _centra_sequenziale_riscalato(y, somma), prodotto_scalare)


def scarti_radici_quadrati(p, q, somma=math.fsum):
    """Somma dei quadrati degli scarti fra le radici delle probabilità."""
    return somma((math.sqrt(a) - math.sqrt(b)) ** 2 for a, b in zip(p, q))


def termine_kl(a, b):
    """Termine della divergenza KL; per a=0 vale zero per continuità."""
    return a * math.log(a / b) if a > 0 else 0


def jensen_shannon_intercalata(p, q):
    """Divergenza JS naturale: somma intercalata dei mezzi termini (CSV)."""
    divergenza = 0.0
    for a, b in zip(p, q):
        media = (a + b) / 2.0
        if a > 0:
            divergenza += termine_kl(a, media) / 2.0
        if b > 0:
            divergenza += termine_kl(b, media) / 2.0
    return divergenza


def jensen_shannon_separata(p, q, somma):
    """Divergenza JS naturale: due somme KL separate (demo)."""
    medio = [(a + b) / 2 for a, b in zip(p, q)]
    def kl(x, y):
        return somma(termine_kl(v, u) for v, u in zip(x, y))
    return (kl(p, medio) + kl(q, medio)) / 2


def hellinger_csv(p, q):
    quadrato = scarti_radici_quadrati(p, q) / 2.0
    return math.sqrt(max(0.0, min(1.0, quadrato)))


def hellinger_demo(p, q, somma):
    return math.sqrt(scarti_radici_quadrati(p, q, somma)) / math.sqrt(2)


def clr(v, somma=sum):
    """Centered log-ratio su componenti strettamente positive."""
    return centra_diretto([math.log(x) for x in v], somma)

def lunghezza_lcss(x, y, tolleranza_valori, tempi_x=None, tempi_y=None,
                   tolleranza_tempo=None):
    """LCSS con memoria O(len(y)); eventuale vincolo sui timestamp.

    I chiamanti validano dati, tolleranze e limiti di complessità.
    """
    n, m = len(x), len(y)
    prev = [0] * (m + 1)
    for i in range(1, n + 1):
        curr = [0] * (m + 1)
        for j in range(1, m + 1):
            if (abs(x[i-1] - y[j-1]) <= tolleranza_valori
                    and (tolleranza_tempo is None
                         or abs(tempi_x[i-1] - tempi_y[j-1]) <= tolleranza_tempo)):
                curr[j] = prev[j-1] + 1
            else:
                curr[j] = max(prev[j], curr[j-1])
        prev = curr
    return prev[m]


def dtw_costo_totale(a, b):
    """DTW con costo locale assoluto, divisa per len(a)+len(b)."""
    n, m = len(a), len(b)
    D = [[math.inf] * (m + 1) for _ in range(n + 1)]
    D[0][0] = 0.0
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            D[i][j] = abs(a[i-1] - b[j-1]) + min(D[i-1][j], D[i][j-1], D[i-1][j-1])
    return D[n][m] / (n + m)


def dtw_costo_medio(x, y, costo_tipo, finestra, peso_ritardo, tau,
                   tempi_x, tempi_y):
    """Minimo del costo per passo, conservando i costi per lunghezza.

    Diverso dalla DTW a costo totale con normalizzazione fissa.
    I parametri devono essere già validati.
    """
    n, m = len(x), len(y)
    # Ogni cammino ammissibile parte da (0,0), termina in (n-1,m-1)
    # e usa esclusivamente i passi (1,0), (0,1), (1,1).
    tabella: list[list[dict[int, float]]] = [
        [dict() for _ in range(m)] for _ in range(n)
    ]
    for i in range(n):
        for j in range(m):
            if finestra is not None and abs(i - j) > finestra:
                continue
            scarto = abs(x[i] - y[j])
            costo_locale = scarto if costo_tipo == "assoluto" else scarto ** 2
            if peso_ritardo is not None:
                costo_locale += peso_ritardo * abs(tempi_x[i] - tempi_y[j]) / tau
            if i == 0 and j == 0:
                tabella[i][j][1] = costo_locale
                continue
            corrente = tabella[i][j]
            for ii, jj in ((i - 1, j), (i, j - 1), (i - 1, j - 1)):
                if ii < 0 or jj < 0:
                    continue
                for lunghezza, costo_precedente in tabella[ii][jj].items():
                    nuova_lunghezza = lunghezza + 1
                    nuovo_costo = costo_precedente + costo_locale
                    if nuovo_costo < corrente.get(nuova_lunghezza, math.inf):
                        corrente[nuova_lunghezza] = nuovo_costo
    cammini = tabella[-1][-1]
    if not cammini:
        raise ValueError("Non esistono cammini di allineamento DTW ammissibili.")
    return min(costo / lunghezza for lunghezza, costo in cammini.items())

def dispersione_centrata(righe, divisore=None, somma=sum):
    """Matrice degli scarti centrati: Gram, covarianza /n oppure /(n-1).

    Righe complete, rettangolari e non vuote; divisore positivo oppure None.
    La scelta del divisore e della somma resta al chiamante.
    """
    n, p = len(righe), len(righe[0])
    medie = [somma(r[j] for r in righe) / n for j in range(p)]
    A = [[somma((r[i] - medie[i]) * (r[j] - medie[j]) for r in righe)
          for j in range(p)] for i in range(p)]
    if divisore is not None:
        return [[v / divisore for v in r] for r in A]
    return A


def gauss_jordan(matrice, tolleranza, *, inclusiva=True, converti_float=True):
    """Inversione con pivot parziale; soglia assoluta fornita dal chiamante.

    La validazione della forma e la scala della soglia sono politiche esterne.
    La modalità inclusiva rifiuta anche un pivot esattamente sulla soglia.
    """
    n = len(matrice)
    A = [(list(map(float, r)) if converti_float else list(r))
         + [float(i == j) for j in range(n)] for i, r in enumerate(matrice)]
    for colonna in range(n):
        pivot = max(range(colonna, n), key=lambda i: abs(A[i][colonna]))
        valore = abs(A[pivot][colonna])
        if valore < tolleranza or (inclusiva and valore == tolleranza):
            return None
        A[colonna], A[pivot] = A[pivot], A[colonna]
        divisore = A[colonna][colonna]
        A[colonna] = [v / divisore for v in A[colonna]]
        for i in range(n):
            if i != colonna:
                fattore = A[i][colonna]
                A[i] = [v - fattore * u for v, u in zip(A[i], A[colonna])]
    return [r[n:] for r in A]


def residuo_prodotti(valore, a, b, n, *, sequenziale=False):
    """Sottrae un prodotto scalare conservando l'ordine aritmetico scelto.

    Calcolatore: sottrazioni successive. CSV: una sola sottrazione della somma.
    """
    if sequenziale:
        for k in range(n):
            valore -= a[k] * b[k]
        return valore
    return valore - sum(a[k] * b[k] for k in range(n))


def fattore_cholesky(matrice, tolleranza, *, sequenziale=False):
    """Fattore triangolare inferiore di una matrice simmetrica validata.

    Restituisce None se un pivot diagonale non supera la soglia del chiamante.
    """
    p = len(matrice)
    L = [[0.0] * p for _ in range(p)]
    for i in range(p):
        for j in range(i + 1):
            valore = float(matrice[i][j]) if sequenziale else matrice[i][j]
            residuo = residuo_prodotti(valore, L[i], L[j], j,
                                       sequenziale=sequenziale)
            if i == j:
                if ((not residuo > tolleranza) if sequenziale else residuo <= tolleranza):
                    return None
                L[i][j] = math.sqrt(residuo)
            else:
                L[i][j] = residuo / L[j][j]
    return L


def risolvi_triangolare_inferiore(L, differenze, *, sequenziale=False):
    """Sostituzione in avanti, Lz=d; L ha diagonale non nulla."""
    z = []
    for i, valore in enumerate(differenze):
        residuo = residuo_prodotti(valore, L[i], z, i, sequenziale=sequenziale)
        z.append(residuo / L[i][i])
    return z


def conteggi_coppie_binarie(coppie):
    """Conteggi delle quattro configurazioni su coppie 0/1 già validate."""
    conteggi = {"n11": 0, "n10": 0, "n01": 0, "n00": 0}
    for a, b in coppie:
        conteggi[f"n{int(a)}{int(b)}"] += 1
    return conteggi


def dissimilarita_binaria_da_conteggi(tipo, c):
    """Coefficienti binari non pesati su almeno una coppia osservata.

    None per Dice/Ochiai con denominatore nullo. Jaccard e Sokal-Sneath
    asimmetrica valgono zero per due vettori nulli.
    """
    n11, n10, n01, n00 = (c[k] for k in ("n11", "n10", "n01", "n00"))
    m = n10 + n01
    a = n11 + n00
    p = a + m
    if not p:
        return None
    if tipo == "hamming":
        return m / p
    if tipo == "rogers_tanimoto":
        return 2 * m / (a + 2 * m)
    if tipo == "sokal_sneath_sym":
        return m / (2 * a + m)
    if tipo == "jaccard":
        return m / (n11 + m) if n11 + m else 0
    if tipo == "sokal_sneath_asym":
        return 2 * m / (n11 + 2 * m) if n11 + 2 * m else 0
    if tipo == "dice":
        denominatore = 2 * n11 + m
        return m / denominatore if denominatore else None
    if tipo == "ochiai":
        px, py = n11 + n10, n11 + n01
        return 1 - n11 / math.sqrt(px * py) if px and py else None
    if tipo == "russell_rao":
        return 1 - n11 / p
    raise ValueError("Misura binaria non riconosciuta.")

# Gerarchie a profondità comune: un nodo è identificato dal prefisso completo.
def leggi_percorso_gerarchico(testo, separatore="/"):
    if not isinstance(testo, str) or separatore not in ("/", "|", ">"):
        raise ValueError("Percorso o separatore gerarchico non valido.")
    percorso = [v.strip() for v in testo.split(separatore)]
    if not percorso or any(not v for v in percorso):
        raise ValueError("Ogni livello del percorso deve avere un'etichetta non vuota.")
    return percorso


def prepara_gerarchia(percorsi, pesi=None):
    """Percorsi di profondità variabile; pesi positivi per livello fino a H."""
    if not isinstance(percorsi, (list, tuple)) or not percorsi or not isinstance(percorsi[0], (list, tuple)) or not percorsi[0]:
        raise ValueError("Occorrono percorsi gerarchici non vuoti.")
    if any(not isinstance(p, (list, tuple)) or not p
           or any(not isinstance(v, str) or not v.strip() for v in p) for p in percorsi):
        raise ValueError("I percorsi devono avere livelli testuali non vuoti.")
    h = max(map(len, percorsi))
    if pesi is None:
        pesi = [1] * h
    if not isinstance(pesi, (list, tuple)) or len(pesi) != h or any(type(w) not in (int, float) or not math.isfinite(w) or w <= 0 for w in pesi):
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


def profondita_lca(a, b):
    l = 0
    for v, w in zip(a, b):
        if v != w:
            break
        l += 1
    return l


def distanza_gerarchica(a, b, pesi=None):
    """Lunghezza del cammino tra i due nodi divisa per il diametro 2H."""
    code = prepara_gerarchia([a, b], pesi)
    return costo_cammino_gerarchico(a, b, code)


def costo_cammino_gerarchico(a, b, code):
    l = profondita_lca(a, b)
    return (code[l] - code[len(a)] + code[l] - code[len(b)]) / 2


def matrice_gerarchica(percorsi, pesi=None, matching=False):
    """Normalizzazione teorica: non dividere ancora per il massimo osservato."""
    code = prepara_gerarchia(percorsi, pesi)
    n = len(percorsi)
    D = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            l = profondita_lca(percorsi[i], percorsi[j])
            D[i][j] = D[j][i] = float(percorsi[i] != percorsi[j]) if matching else costo_cammino_gerarchico(percorsi[i], percorsi[j], code)
    return D
