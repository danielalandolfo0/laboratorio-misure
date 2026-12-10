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
