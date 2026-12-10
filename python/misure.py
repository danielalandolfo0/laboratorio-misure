"""Misure elementari: primo modulo Python del calcolatore.

La fase di migrazione preserva le convenzioni di js/misure.js.
Le misure binarie qui implementate operano su vettori completi e non vuoti.
La gestione dei dati mancanti dei CSV resta nel motore di preprocessing.
"""
import math
from collections.abc import Sequence


def _numero_finito(valore):
    return type(valore) in (int, float) and math.isfinite(valore)


def conteggi_binari(x: Sequence, y: Sequence) -> dict[str, int]:
    """Restituisce n11, n10, n01 e n00 per due vettori binari."""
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
