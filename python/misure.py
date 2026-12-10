"""Misure elementari: primo modulo Python del calcolatore.

La fase di migrazione preserva le convenzioni di js/misure.js.
Le misure binarie qui implementate operano su vettori completi e non vuoti.
La gestione dei dati mancanti dei CSV resta nel motore di preprocessing.
"""
import math
from collections.abc import Sequence


def _numero_finito(valore):
    return type(valore) in (int, float) and math.isfinite(valore)


def _valida_vettori(x: Sequence, y: Sequence) -> None:
    if not isinstance(x, (list, tuple)) or not isinstance(y, (list, tuple)):
        raise ValueError("x e y devono essere vettori numerici.")
    if not x or not y:
        raise ValueError("I vettori non possono essere vuoti.")
    if len(x) != len(y):
        raise ValueError(
            f"I vettori devono avere la stessa dimensione: "
            f"x ne ha {len(x)}, y ne ha {len(y)}."
        )
    if any(not _numero_finito(v) for v in (*x, *y)):
        raise ValueError("Tutte le coordinate devono essere numeri finiti.")


def conteggi_binari(x: Sequence, y: Sequence) -> dict[str, int]:
    """Restituisce n11, n10, n01 e n00 per due vettori binari."""
    _valida_vettori(x, y)
    if any(v not in (0, 1) for v in (*x, *y)):
        raise ValueError(
            "Per le misure binarie ogni coordinata deve essere uguale a 0 oppure 1."
        )
    conteggi = {"n11": 0, "n10": 0, "n01": 0, "n00": 0}
    for a, b in zip(x, y):
        conteggi[f"n{int(a)}{int(b)}"] += 1
    return conteggi


def calcola_binaria(tipo: str, x: Sequence, y: Sequence,
                    parametri: dict | None = None) -> dict:
    """Calcola la misura e restituisce lo stesso schema del calcolatore JS.

    Per weighted_binary il valore è una similarità, non una distanza.
    Il campo storico 'distanza' è conservato per compatibilità con il
    calcolatore; non implica che il coefficiente soddisfi gli assiomi
    di una metrica.
    """
    parametri = {} if parametri is None else parametri
    c = conteggi_binari(x, y)
    n11, n10, n01, n00 = (c[k] for k in ("n11", "n10", "n01", "n00"))
    m = n10 + n01
    a = n11 + n00
    p = len(x)

    def non_definita(messaggio):
        return {
            "definita": False, "valore": None, "distanza": None,
            "conteggi": c, "messaggio": messaggio,
        }

    if tipo == "weighted_binary":
        lam, mu, nu = (parametri.get(k) for k in ("lambda", "mu", "nu"))
        if any(not _numero_finito(v) or v < 0 for v in (lam, mu, nu)):
            raise ValueError("I pesi λ, μ e ν devono essere non negativi.")
        numeratore = lam * n11 + mu * n00
        denominatore = numeratore + nu * m
        if denominatore == 0:
            return non_definita(
                "La similarità pesata non è definita perché il denominatore è nullo."
            )
        valore = numeratore / denominatore
    elif tipo == "hamming":
        valore = m / p
    elif tipo == "rogers_tanimoto":
        valore = 2 * m / (a + 2 * m)
    elif tipo == "sokal_sneath_sym":
        valore = m / (2 * a + m)
    elif tipo == "jaccard":
        valore = m / (n11 + m) if n11 + m else 0
    elif tipo == "sokal_sneath_asym":
        valore = 2 * m / (n11 + 2 * m) if n11 + 2 * m else 0
    elif tipo == "dice":
        denominatore = 2 * n11 + m
        if denominatore == 0:
            return non_definita("Dice non è definita per due vettori entrambi nulli.")
        valore = m / denominatore
    elif tipo == "ochiai":
        px, py = n11 + n10, n11 + n01
        if px == 0 or py == 0:
            return non_definita(
                "Ochiai non è definita se almeno uno dei due vettori è nullo."
            )
        valore = 1 - n11 / math.sqrt(px * py)
    elif tipo == "russell_rao":
        valore = 1 - n11 / p
    else:
        raise ValueError("Misura binaria non riconosciuta.")

    return {"definita": True, "valore": valore, "distanza": valore, "conteggi": c}


def calcola_binaria_json(tipo: str, x_json: str, y_json: str,
                        parametri_json: str) -> str:
    """Interfaccia JSON per il browser; nessuna logica matematica aggiuntiva."""
    import json
    try:
        risultato = calcola_binaria(tipo, json.loads(x_json), json.loads(y_json),
                                    json.loads(parametri_json))
        # JSON non ammette NaN o infinito. Come il calcolatore JS, il
        # frontend visualizza un valore non finito come "Non definita".
        for chiave in ("valore", "distanza"):
            valore = risultato[chiave]
            if valore is not None and not math.isfinite(valore):
                risultato[chiave] = None
        return json.dumps({"ok": True, "risultato": risultato}, allow_nan=False)
    except (ValueError, TypeError, OverflowError) as errore:
        return json.dumps({"ok": False, "errore": str(errore)})


# Famiglia di Minkowski. Le funzioni restituiscono anche i contributi
# per coordinata, necessari per i grafici del calcolatore.
def _valida_positivi(valori, dimensione, nome):
    if not isinstance(valori, (list, tuple)) or len(valori) != dimensione:
        raise ValueError(f"{nome} deve contenere esattamente {dimensione} valori.")
    if any(not _numero_finito(v) or v <= 0 for v in valori):
        raise ValueError(f"{nome} deve contenere soltanto valori strettamente positivi.")


def _potenza_non_negativa(base, q):
    """I contributi grezzi possono eccedere il range dei float."""
    try:
        return math.pow(base, q)
    except OverflowError:
        return math.inf


def _norma_pesata_stabile(scarti, q, pesi):
    """Norma pesata senza normalizzare i pesi.

    Riprende la formulazione logaritmica di preprocessing.py:
    il massimo degli scarti è estratto prima di elevare a potenza.
    """
    massimo = max(scarti)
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


def calcola_minkowski(tipo: str, x: Sequence, y: Sequence,
                       parametri: dict | None = None) -> dict:
    """Manhattan, Euclidea, Chebyshev, Minkowski e varianti pesate.

    Il risultato contiene i contributi non normalizzati, come il
    calcolatore JS. La norma è valutata separatamente dai contributi
    per evitare overflow e underflow intermedi.
    """
    _valida_vettori(x, y)
    parametri = {} if parametri is None else parametri
    scarti = [abs(float(a) - float(b)) for a, b in zip(x, y)]
    if tipo == "chebyshev":
        contributi = scarti[:]
        valore = max(scarti)
    elif tipo == "standardized_euclidean":
        scale = parametri.get("scale")
        _valida_positivi(scale, len(x), "Il vettore delle scale")
        standardizzati = [d / float(s) for d, s in zip(scarti, scale)]
        contributi = [_potenza_non_negativa(d, 2) for d in standardizzati]
        valore = math.hypot(*standardizzati)
    elif tipo in ("manhattan", "euclidean", "minkowski", "weighted_minkowski"):
        q = {"manhattan": 1, "euclidean": 2}.get(tipo, parametri.get("q"))
        if not _numero_finito(q) or q < 1:
            if tipo == "weighted_minkowski":
                raise ValueError("Per Minkowski pesata occorre q ≥ 1.")
            raise ValueError("Per la distanza di Minkowski è necessario q ≥ 1.")
        pesi = parametri.get("pesi") if tipo == "weighted_minkowski" else None
        if tipo == "weighted_minkowski":
            _valida_positivi(pesi, len(x), "Il vettore dei pesi")
            contributi = [float(w) * _potenza_non_negativa(d, q)
                          for w, d in zip(pesi, scarti)]
            valore = _norma_pesata_stabile(scarti, q, pesi)
        else:
            contributi = [_potenza_non_negativa(d, q) for d in scarti]
            if q == 1:
                valore = sum(scarti)
            elif q == 2:
                valore = math.hypot(*scarti)
            else:
                valore = _norma_pesata_stabile(scarti, q, [1.0] * len(scarti))
    else:
        raise ValueError("Misura numerica non riconosciuta.")
    return {"definita": True, "valore": valore, "distanza": valore,
            "scarti": scarti, "contributi": contributi}


def _risultato_numerico_json(calcola, tipo: str, x_json: str, y_json: str,
                             parametri_json: str) -> str:
    """Trasmette la distanza e i contributi, senza produrre JSON non valido."""
    import json
    try:
        risultato = calcola(tipo, json.loads(x_json), json.loads(y_json),
                            json.loads(parametri_json))
        for chiave in ("valore", "distanza"):
            if risultato.get(chiave) is not None and not math.isfinite(risultato[chiave]):
                risultato[chiave] = None
        for chiave in ("scarti", "contributi"):
            if chiave in risultato:
                risultato[chiave] = [v if math.isfinite(v) else None
                                     for v in risultato[chiave]]
        return json.dumps({"ok": True, "risultato": risultato}, allow_nan=False)
    except (ValueError, TypeError, OverflowError) as errore:
        return json.dumps({"ok": False, "errore": str(errore)})


# Altre dissimilarità numeriche del calcolatore.
def cholesky(matrice, dimensione):
    """Fattorizzazione S = L L^T con le tolleranze del calcolatore JS."""
    p = dimensione
    if (not isinstance(matrice, (list, tuple)) or len(matrice) != p
            or any(not isinstance(r, (list, tuple)) or len(r) != p
                   for r in matrice)):
        raise ValueError(f"La matrice S deve avere dimensione {p}×{p}.")
    if any(not _numero_finito(v) for r in matrice for v in r):
        raise ValueError("La matrice S deve contenere soltanto valori finiti.")
    scala = max(1.0, *(abs(v) for r in matrice for v in r))
    tolleranza = 1e-10 * scala
    for i in range(p):
        for j in range(i + 1, p):
            if abs(matrice[i][j] - matrice[j][i]) > tolleranza:
                raise ValueError("La matrice S deve essere simmetrica.")
    L = [[0.0] * p for _ in range(p)]
    for i in range(p):
        for j in range(i + 1):
            residuo = float(matrice[i][j])
            for k in range(j):
                residuo -= L[i][k] * L[j][k]
            if i == j:
                if not residuo > tolleranza:
                    raise ValueError("La matrice S deve essere definita positiva.")
                L[i][j] = math.sqrt(residuo)
            else:
                L[i][j] = residuo / L[j][j]
    return L


def calcola_altre_numeriche(tipo: str, x: Sequence, y: Sequence,
                             parametri: dict | None = None) -> dict:
    """Mahalanobis, Canberra, Bray-Curtis e chi-quadrato simmetrica.

    Per Bray-Curtis il doppio zero resta non definito nel calcolatore,
    senza alterare la convenzione eventualmente scelta nel percorso CSV.
    """
    _valida_vettori(x, y)
    parametri = {} if parametri is None else parametri
    x, y = [float(v) for v in x], [float(v) for v in y]
    scarti = [abs(a - b) for a, b in zip(x, y)]
    if tipo == "mahalanobis":
        L = cholesky(parametri.get("matrice"), len(x))
        z = []
        for i, (a, b) in enumerate(zip(x, y)):
            residuo = a - b
            for k in range(i):
                residuo -= L[i][k] * z[k]
            z.append(residuo / L[i][i])
        contributi = [_potenza_non_negativa(v, 2) for v in z]
        valore = math.hypot(*z)
    elif tipo == "canberra":
        contributi = []
        for a, b in zip(x, y):
            scala = max(abs(a), abs(b))
            if scala == 0:
                contributi.append(0.0)
            else:
                aa, bb = a / scala, b / scala
                contributi.append(abs(aa - bb) / (abs(aa) + abs(bb)))
        valore = math.fsum(contributi)
    elif tipo == "bray_curtis":
        if any(v < 0 for v in (*x, *y)):
            raise ValueError("Bray–Curtis richiede coordinate non negative.")
        scala = max(*x, *y)
        contributi = scarti[:]
        if scala == 0:
            return {"definita": False, "valore": None, "contributi": contributi,
                    "messaggio": "Bray–Curtis non è definita per due vettori entrambi nulli."}
        numeratore = math.fsum(abs(a / scala - b / scala) for a, b in zip(x, y))
        denominatore = math.fsum(a / scala + b / scala for a, b in zip(x, y))
        valore = numeratore / denominatore
    elif tipo == "chi_square":
        if any(v < 0 for v in (*x, *y)):
            raise ValueError("La distanza χ² simmetrica richiede coordinate non negative.")
        # Calcolo la radice di ogni termine prima dell'aggregazione.
        # |a-b| / sqrt(a+b) = sqrt(s) * |a/s-b/s| / sqrt(a/s+b/s).
        radici = []
        for a, b in zip(x, y):
            scala = max(a, b)
            if scala == 0:
                radici.append(0.0)
            else:
                aa, bb = a / scala, b / scala
                radici.append(math.sqrt(scala) * abs(aa - bb) / math.sqrt(aa + bb))
        contributi = [_potenza_non_negativa(v, 2) for v in radici]
        valore = math.hypot(*radici)
    else:
        raise ValueError("Misura numerica non riconosciuta.")
    return {"definita": True, "valore": valore, "distanza": valore,
            "scarti": scarti, "contributi": contributi}


def calcola_minkowski_json(tipo: str, x_json: str, y_json: str,
                          parametri_json: str) -> str:
    return _risultato_numerico_json(calcola_minkowski, tipo, x_json, y_json, parametri_json)


def calcola_altre_numeriche_json(tipo: str, x_json: str, y_json: str,
                                parametri_json: str) -> str:
    return _risultato_numerico_json(calcola_altre_numeriche, tipo, x_json, y_json, parametri_json)


# Similarità e correlazioni: non si trasformano implicitamente in distanze.
def _coseno_stabile(x, y):
    """Normalizza le direzioni prima del prodotto scalare."""
    sx, sy = max(map(abs, x)), max(map(abs, y))
    if sx == 0 or sy == 0:
        return None
    a, b = [v / sx for v in x], [v / sy for v in y]
    na, nb = math.hypot(*a), math.hypot(*b)
    valore = math.fsum((u / na) * (v / nb) for u, v in zip(a, b))
    return max(-1.0, min(1.0, valore))


def _centra_stabile(vettore):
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
    return _coseno_stabile(_centra_stabile(x), _centra_stabile(y))


def ranghi_medi(vettore):
    """Ranghi crescenti, indicizzati da 1, con rango medio per pari merito."""
    ordinati = sorted(range(len(vettore)), key=vettore.__getitem__)
    ranghi = [0.0] * len(vettore)
    i = 0
    while i < len(ordinati):
        h = i + 1
        while h < len(ordinati) and vettore[ordinati[h]] == vettore[ordinati[i]]:
            h += 1
        rango = (i + 1 + h) / 2
        for k in range(i, h):
            ranghi[ordinati[k]] = rango
        i = h
    return ranghi


def calcola_correlazione(tipo: str, x: Sequence, y: Sequence,
                         parametri: dict | None = None) -> dict:
    """Coseno, Pearson, Spearman e Kendall tau-b, con dettagli per la UI."""
    _valida_vettori(x, y)
    x, y = [float(v) for v in x], [float(v) for v in y]
    dettagli = {}
    if tipo == "cosine":
        valore = _coseno_stabile(x, y)
        messaggio = "La similarità coseno non è definita se almeno uno dei due vettori è nullo."
    elif tipo == "pearson":
        valore = coefficiente_pearson(x, y)
        messaggio = "Pearson non è definita se almeno uno dei due vettori è costante."
    elif tipo in ("spearman", "kendall_tau_b"):
        rx, ry = ranghi_medi(x), ranghi_medi(y)
        dettagli = {"ranghiX": rx, "ranghiY": ry}
        if tipo == "spearman":
            valore = coefficiente_pearson(rx, ry)
            messaggio = ("Spearman non è definita se almeno uno dei due vettori "
                         "assegna lo stesso rango a tutte le coordinate.")
        else:
            C = D = Tx = Ty = 0
            for i in range(len(x) - 1):
                for h in range(i + 1, len(x)):
                    sx = (x[i] > x[h]) - (x[i] < x[h])
                    sy = (y[i] > y[h]) - (y[i] < y[h])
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
            dettagli["conteggiRango"] = {"C": C, "D": D, "Tx": Tx, "Ty": Ty}
            denominatore = math.sqrt((C + D + Tx) * (C + D + Ty))
            valore = (C - D) / denominatore if denominatore else None
            if valore is not None:
                valore = max(-1.0, min(1.0, valore))
            messaggio = "Kendall τb non è definito perché non vi sono abbastanza coppie confrontabili."
    else:
        raise ValueError("Misura numerica non riconosciuta.")
    risultato = {"definita": valore is not None, "valore": valore,
                 "distanza": None, "scarti": [], "contributi": []}
    if valore is None:
        risultato["messaggio"] = messaggio
    else:
        risultato["coefficiente"] = valore
    risultato.update(dettagli)
    return risultato


def calcola_correlazione_json(tipo: str, x_json: str, y_json: str,
                              parametri_json: str) -> str:
    return _risultato_numerico_json(calcola_correlazione, tipo, x_json, y_json, parametri_json)


# Stringhe: un simbolo per punto di codice Unicode, come Array.from in JS.
def _simboli(testo):
    if isinstance(testo, str):
        return list(testo)
    if isinstance(testo, (list, tuple)) and all(isinstance(s, str) for s in testo):
        return list(testo)
    raise ValueError("Le stringhe devono essere sequenze di simboli.")


def matrice_levenshtein(x, y):
    """D[i][j]: distanza di edit tra i prefissi di lunghezza i e j."""
    x, y = _simboli(x), _simboli(y)
    n, m = len(x), len(y)
    D = [[0] * (m + 1) for _ in range(n + 1)]
    D[0] = list(range(m + 1))
    for i in range(1, n + 1):
        D[i][0] = i
        for j in range(1, m + 1):
            D[i][j] = min(D[i - 1][j] + 1, D[i][j - 1] + 1,
                          D[i - 1][j - 1] + (x[i - 1] != y[j - 1]))
    return D


def matrice_damerau_levenshtein(x, y):
    """Versione completa, non Optimal String Alignment; costi unitari."""
    x, y = _simboli(x), _simboli(y)
    n, m = len(x), len(y)
    infinito = n + m
    H = [[0] * (m + 2) for _ in range(n + 2)]
    H[0][0] = infinito
    for i in range(n + 1):
        H[i + 1][0], H[i + 1][1] = infinito, i
    for j in range(m + 1):
        H[0][j + 1], H[1][j + 1] = infinito, j
    ultima_riga = {}
    for i in range(1, n + 1):
        ultima_colonna = 0
        for j in range(1, m + 1):
            i1, j1 = ultima_riga.get(y[j - 1], 0), ultima_colonna
            costo = int(x[i - 1] != y[j - 1])
            if costo == 0:
                ultima_colonna = j
            H[i + 1][j + 1] = min(
                H[i][j] + costo,
                H[i + 1][j] + 1,
                H[i][j + 1] + 1,
                H[i1][j1] + (i - i1 - 1) + 1 + (j - j1 - 1),
            )
        ultima_riga[x[i - 1]] = i
    return {"valore": H[n + 1][m + 1], "matrice": [r[1:] for r in H[1:]]}


def calcola_stringa(tipo: str, testo_x, testo_y, parametri=None) -> dict:
    """Distanze di Hamming e di edit, con i dettagli per la visualizzazione."""
    x, y = _simboli(testo_x), _simboli(testo_y)
    n, m = len(x), len(y)
    dettagli = {"simboliX": x, "simboliY": y}
    if tipo in ("string_hamming", "string_hamming_normalized"):
        if n != m:
            raise ValueError("La distanza di Hamming richiede stringhe della stessa lunghezza.")
        if tipo == "string_hamming_normalized" and n == 0:
            raise ValueError("La Hamming normalizzata non è definita per due stringhe vuote.")
        confronti = [{"simboloX": a, "simboloY": b, "diverso": a != b}
                     for a, b in zip(x, y)]
        distanza = sum(c["diverso"] for c in confronti)
        valore = distanza / n if tipo == "string_hamming_normalized" else distanza
        dettagli["confronti"] = confronti
    elif tipo in ("levenshtein", "levenshtein_normalized"):
        if tipo == "levenshtein_normalized" and max(n, m) == 0:
            raise ValueError("La Levenshtein normalizzata non è definita per due stringhe vuote.")
        matrice = matrice_levenshtein(x, y)
        distanza = matrice[n][m]
        valore = distanza / max(n, m) if tipo == "levenshtein_normalized" else distanza
        dettagli["matrice"] = matrice
    elif tipo == "damerau_levenshtein":
        risultato = matrice_damerau_levenshtein(x, y)
        valore = risultato["valore"]
        dettagli["matrice"] = risultato["matrice"]
    else:
        raise ValueError("Misura per stringhe non riconosciuta.")
    return {"definita": True, "valore": valore, "distanza": valore, **dettagli}


def calcola_stringa_json(tipo: str, x_json: str, y_json: str,
                         parametri_json: str) -> str:
    """Interfaccia per Pyodide; i simboli sono trasmessi senza normalizzazione."""
    import json
    try:
        risultato = calcola_stringa(tipo, json.loads(x_json), json.loads(y_json),
                                    json.loads(parametri_json))
        return json.dumps({"ok": True, "risultato": risultato}, allow_nan=False)
    except (ValueError, TypeError, OverflowError) as errore:
        return json.dumps({"ok": False, "errore": str(errore)})
