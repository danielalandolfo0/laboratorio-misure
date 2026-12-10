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
