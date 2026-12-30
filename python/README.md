# Guida alla revisione matematica del laboratorio

Questa guida descrive l'implementazione, non sostituisce le definizioni e i
requisiti del documento teorico. I nomi delle funzioni sono riferimenti
ricercabili nel codice; non sono riferimenti a numeri di riga destinati a
cambiare. Le formule equivalenti in aritmetica esatta non sono necessariamente
equivalenti in aritmetica floating point.

## Architettura e punti di ingresso

Il calcolo avviene nel browser con Python (Pyodide 0.29.0); non richiede un
server Python. JavaScript conserva la gestione dell'interfaccia, il
questionario, la navigazione e le chiamate ai motori. Per il calcolatore e
l'apprendimento esiste un fallback JS quando il motore Python non è disponibile;
il fallback non è un secondo motore da modificare indipendentemente.

| File | Responsabilità | Punti di ingresso |
|---|---|---|
| [matematica_base.py](matematica_base.py) | Primitive condivise, senza interfaccia | funzioni pure, elencate sotto |
| [misure.py](misure.py) | Calcolatore elementare, validazione e dettagli del calcolo | `calcola_binaria`, `calcola_minkowski`, `calcola_altre_numeriche`, `calcola_correlazione`, `calcola_stringa` |
| [metric_learning.py](metric_learning.py) | Apprendimento su Linnerud, PAPILA e categorie/prodotti | `apprendi`, `apprendi_json` |
| [preprocessing.py](preprocessing.py) | CSV: importazione, tipi, preprocessing, piano, calcolo e rapporto | `analizza_csv_json`, `crea_piano_json`, `calcola_matrice_json`, `crea_rapporto_json` |
| [prepara_papila.py](prepara_papila.py) | Preparazione dei dati PAPILA | script di preparazione, non motore di apprendimento |

I ponti [preprocessing-python.js](../js/preprocessing-python.js) e
[learning-python.js](../js/learning-python.js) caricano il modulo comune prima
dei moduli chiamanti. Le funzioni JSON sono adattatori, non definizioni
matematiche. I fallback servono alla compatibilità: la loro parità deve
essere controllata separatamente.

## Mappa delle primitive

| Argomento | Funzioni in matematica_base.py |
|---|---|
| Statistica | `quantile_lineare`, `media_dev_std`, `ranghi_medi` |
| Minkowski | `norma_pesata_logaritmica` |
| Canberra e Bray–Curtis | `contributi_canberra`, `rapporto_bray_curtis` |
| Stringhe | `discordanza_simboli`, `levenshtein`, `damerau_levenshtein` |
| Kendall | `kendall_conteggi`, `kendall_da_conteggi` |
| Coseno e Pearson | `coseno_stabile`, `centra_stabile`, `coefficiente_pearson`, `centra_diretto`, `coseno_sequenziale`, `pearson_sequenziale` |
| Hellinger e Jensen–Shannon | `scarti_radici_quadrati`, `hellinger_csv`, `hellinger_demo`, `termine_kl`, `jensen_shannon_intercalata`, `jensen_shannon_separata` |
| Composizioni | `clr` |
| Sequenze | `lunghezza_lcss`, `dtw_costo_totale`, `dtw_costo_medio` |
| Algebra lineare | `dispersione_centrata`, `gauss_jordan`, `residuo_prodotti`, `fattore_cholesky`, `risolvi_triangolare_inferiore` |
| Misure binarie | `conteggi_coppie_binarie`, `dissimilarita_binaria_da_conteggi` |

La validazione dei domini e le politiche sui mancanti restano nei chiamanti.
Alcune operazioni volutamente non sono unificate: ad esempio le somme
sequenziali del trainer, il calcolo di Chi-quadrato, le varianti di
normalizzazione e le eliminazioni per i test di rango. Non tutte le
dissimilarità sono metriche; la simmetria e la diagonale nulla non
implicano la disuguaglianza triangolare.

## Convenzioni da confrontare durante la revisione

- **Minkowski pesata:** \((\sum_j w_j|x_j-y_j|^q)^{1/q}\).
  I pesi non sono normalizzati nella norma pesata; l'aggregazione e
  la modalità pairwise del CSV hanno un contratto diverso.
- **Riscalamento:** `media_dev_std` usa il divisore n; quantili
  interpolati alla posizione (n-1)p e ranghi medi per i pari merito.
  Il trainer conserva la somma sequenziale della versione JS.
- **Binari:** Hamming, Rogers–Tanimoto, Jaccard e Dice sono condivise
  da calcolatore e CSV. Quest'ultimo considera solo coordinate
  osservate congiuntamente; nessuna coordinata comune significa
  valore indefinito. Due vettori nulli: Jaccard = 0, Dice e Ochiai
  (quando applicabile) indefiniti. Il trainer mantiene Jaccard
  nella forma 1 - intersezione/unione per parità numerica.
- **Correlazioni:** il calcolatore restituisce il coefficiente,
  non necessariamente una distanza; Pearson/Spearman nel CSV
  diventano 1-r, Kendall tau-b diventa (1-r)/2. Calcolatore e CSV
  condividono il calcolo stabilizzato; il trainer conserva le somme
  sequenziali. Il denominatore maggiore di 1e-12 seleziona il
  calcolo diretto, non è più una condizione di ammissibilità.
- **Distribuzioni:** Hellinger e radice di Jensen–Shannon su
  probabilità ottenute da masse non negative di totale positivo.
  Nel CSV la radice della divergenza JS naturale divisa per ln(2)
  è normalizzata in [0,1]; nel trainer si usa la radice della
  divergenza naturale e poi la normalizzazione della matrice.
  La convenzione 0 log(0/m)=0 non implica pseudoconteggi.
  Aitchison richiede componenti strettamente positive.
- **DTW:** il trainer calcola min_P C(P)/(n+m), con costo locale
  assoluto; il CSV calcola min_P C(P)/|P|, con costo locale e
  eventuali vincoli configurabili. Sono due problemi distinti.
  Nel secondo caso la programmazione dinamica conserva il minimo
  costo per ogni lunghezza di cammino. LCSS condivide la ricorrenza
  e la normalizzazione 1-L/min(n,m), ma le tolleranze differiscono.
- **Covarianza:** il CSV usa la dispersione centrata divisa per n-1,
  il trainer per n. I test numerici di rango non sono prove esatte
  di invertibilità. Il calcolatore riceve S dall'utente; CSV e
  calcolatore possono risolvere Lz=x-y con S=LL^T. Anche il trainer
  usa Cholesky, su una covarianza equilibrata per colonna.
  Ridge e pseudoinversa nel CSV
  sono varianti esplicite, non correzioni automatiche.

## Apprendimento: ordine di lettura

In [metric_learning.py](metric_learning.py):

1. `riscala_vettori`, `filtra_misure_demo`, `_prepara_blocchi`:
   preparazione dei blocchi, ammissibilità e matrici candidate.
   `matrice_normalizzata` divide per il massimo positivo osservato
   (matrice nulla lasciata nulla; convenzione numerica specifica
   per Aitchison).
2. `vincoli_coerenti`: trasforma le risposte in confronti fra
   coppie e rimuove i vincoli contraddittori secondo il criterio
   implementato.
3. `funzione_obiettivo`, `sottogradiente`, `proiezione_simplesso`,
   `ottimizza_pesi`: per una scelta fissata di misura in ogni
   blocco, sia \(\Delta_k\) il vettore delle differenze di
   dissimilarità fra coppia preferita e altra coppia. Si minimizza
   sul simplesso dei pesi

   \[
   F(w)=\frac1m\sum_{k=1}^m\max(0,\gamma+w^T\Delta_k)
        +\lambda\sum_{r=1}^b(w_r-1/b)^2,
   \qquad w\ge0,\quad\sum_r w_r=1.
   \]

   Default: gamma=0.05, lambda=0.01; 1800 iterazioni di
   sottogradiente proiettato, passo 0.18/sqrt(t+1), miglior
   iterato osservato. Per misure fissate il problema è convesso
   (strettamente convesso se lambda>0), ma l'algoritmo finito
   non certifica l'ottimo esatto.
4. `cerca_configurazione`: ricerca esaustiva fino a 256
   configurazioni, oltre tale soglia ricerca coordinata con
   al massimo sei partenze e otto passate. Non garantisce
   l'ottimo globale discreto; anche nella ricerca esaustiva
   l'ottimizzazione interna è numerica e finita.
5. `matrice_aggregata`: somma pesata delle matrici locali;
   `matrice_ranghi`: ordinamento per dissimilarità, con criterio
   di parità esatta basato sugli identificatori; il riferimento è primo. `apprendi` coordina
   i passaggi e restituisce la matrice dei ranghi.

## CSV: ordine di lettura

In [preprocessing.py](preprocessing.py), partire da
`calcola_matrice` e `calcola_matrice_json` per ricostruire il flusso;
`calcola_matrice_numerica`, `_distanza_numerica`,
`_distanza_specializzata`, `_distanza_vettori_binari`,
`calcola_matrice_gower` sono i principali punti di calcolo locale.
`_normalizza_per_aggregazione_con_diagnostica` gestisce la
normalizzazione per l'aggregazione; `_valida_matrice_finale`
controlla gli invarianti. I mancanti e i contributi non definiti
non sono sostituiti automaticamente con zero. In particolare,
una coppia senza alcun contributo valido blocca la matrice finale.

## Correzioni matematiche successive al refactoring

- Kendall: sostituito il confronto per prodotto degli scarti con il
  confronto diretto degli ordini anche nel CSV. Evita che il prodotto
  di due scarti non nulli arrotondato a zero trasformi una concordanza
  in discordanza. Test con scarti subnormali, grandi, pari merito e
  dissimilarità (1-tau)/2.

- Ranghi ordinali: riferimento sempre al rango 1; altre istanze
  ordinate per dissimilarità crescente e identificatore numerico
  a parità esatta. La tolleranza di confronto a coppie è stata rimossa
  solo dall'ordinamento dei ranghi, non dalla loss o dalla verifica
  delle preferenze. L'ordine totale è riproducibile anche nel fallback.

- Pearson e coseno nel CSV: adottato il calcolo stabilizzato già
  utilizzato dal calcolatore. La diagnostica delle correlazioni fra
  colonne e Spearman (Pearson sui ranghi medi) usano lo stesso nucleo.
  Non sono cambiate le regole sui mancanti né la normalizzazione
  teorica delle dissimilarità.

- Coseno e Pearson del trainer: la soglia assoluta sul denominatore
  seleziona un calcolo riscalato anziché escludere profili validi.
  Per Pearson, profili centrati con ampiezza al più 1e-6 della scala
  originale usano inoltre traslazione prima della centratura.
  Si preserva il calcolo sequenziale diretto nel regime ordinario.
  Sono esclusi solo i vettori nulli (coseno) o costanti (Pearson)
  per questi coefficienti su dati finiti; il filtro preliminare
  e la verifica dopo riscalamento restano distinti.

- Mahalanobis del trainer: traslazione e riscalamento interno
  invertibile per colonna, seguiti dalla fattorizzazione Cholesky
  della covarianza con divisore n. Il filtro preliminare e il
  calcolo condividono la soglia 1e-10 moltiplicata per il massimo
  valore assoluto della covarianza equilibrata. Si calcola la
  norma della soluzione triangolare, senza invertire S. Il
  riscalamento interno preserva la distanza in aritmetica esatta;
  non modifica le altre misure del blocco. Non si introduce ridge
  né pseudoinversa. La soglia è numerica, non un test esatto di rango.

## Revisione dell'ottimizzatore e punto di arresto

Il metodo del sottogradiente proiettato è mantenuto per compatibilità con
la versione collaudata. Per misure fissate e m>0 il problema è
equivalentemente un programma quadratico convesso:

\[
\min_{w,\xi}\quad \frac1m\sum_k\xi_k+
\lambda\|w-u\|_2^2,
\qquad w\in\Delta_b,\quad
\xi_k\ge0,\quad \xi_k\ge\gamma+w^T\Delta_k.
\]

Questa formulazione suggerisce un futuro risolutore QP (LP se lambda=0),
ma non è l'algoritmo adottato nella versione corrente.

Per due blocchi si pone w=(t,1-t), t in [0,1]. L'obiettivo è
quadratico a tratti; i punti angolosi sono gli zeri degli argomenti
delle hinge. Il minimo si trova esaminando estremi, punti angolosi e
punti stazionari nei tratti. Il test indipendente
`test_minimi_analitici_due_blocchi` usa questo oracolo su sei problemi
e verifica un gap in valore inferiore a 4e-4 per ciascuno, non una
garanzia generale.

Esempio: delta=(-1,1), gamma=.05, lambda=.01.
Il minimo esatto è in t=.525, con F=.0000125. L'algoritmo
storico restituisce circa t=.633788, F=.000357984. Un gap piccolo
in valore non implica pesi vicini: in questo esempio il peso è
sensibilmente diverso. Non dichiarare quindi ottimalità dei pesi.
Si lascia l'eventuale sostituzione del risolutore a una fase separata,
da valutare con il professore.

La migrazione dei motori attivi, l'unificazione principale e le
correzioni numeriche sopra descritte costituiscono il punto di
arresto della revisione. Il vecchio `js/metric-learning.js` è
conservato come riferimento storico; le pagine demo caricano
`metric-learning-python-fallback.js` come fallback, non il vecchio
trainer. Non si presume una verifica formale di tutti i requisiti
del documento teorico.

## Limiti aperti (non corretti dal refactoring)

- Le soglie assolute/relative di rango, inversione e Cholesky
  sono differenti fra motori; resta da verificarne la dipendenza
  dalla scala. La stabilità delle altre operazioni di preprocessing
  non è garantita dalle correzioni delle correlazioni.
- La soluzione numerica della loss e la ricerca discreta non
  costituiscono una certificazione dell'ottimo globale.

La correzione di questi punti richiede interventi separati,
con test analitici e verifica del cambiamento di comportamento.
Non vanno confusi con una semplice eliminazione di duplicazioni.

## Verifiche riproducibili

Dalla radice del repository, con Python 3.11 e Node.js 22:

```sh
npm test
```

La suite include test Python, JS, casi limite e integrazione.
[test_metric_learning.py](../test/test_metric_learning.py) comprende
test della loss, della proiezione, confronti con il trainer JS
e test delle primitive condivise. I file
[test_misure_binarie.py](../test/test_misure_binarie.py),
[test_misure_numeriche.py](../test/test_misure_numeriche.py),
[test_altre_misure.py](../test/test_altre_misure.py),
[test_correlazioni.py](../test/test_correlazioni.py) e
[test_stringhe.py](../test/test_stringhe.py) coprono il calcolatore.
Per il CSV: [test_preprocessing.py](../test/test_preprocessing.py),
[test_integrazione.py](../test/test_integrazione.py) e
[test_casi_limite.py](../test/test_casi_limite.py).

I workflow [tests.yml](../.github/workflows/tests.yml) e
[browser-e2e.yml](../.github/workflows/browser-e2e.yml) verificano
rispettivamente la suite e il comportamento in Chromium reale,
compresa l'esecuzione di Python nel browser. Il successo del
collaudo è evidenza di regressione, non prova formale della
correttezza matematica su tutti gli input.


## Distanze su percorsi gerarchici

Un percorso è una lista non vuota di etichette; ciascun nodo è identificato
dall'intero prefisso. I percorsi possono terminare a profondità diversa.
Sia ℓ la lunghezza del massimo prefisso comune e sia H la massima profondità
osservata nel blocco (o, nel calcolatore, nei due percorsi confrontati).
Se ogni arco ha lunghezza uno, Rada normalizzata è

`d(x,y) = (|x|+|y|-2ℓ)/(2H)`.

Con pesi positivi per livello `w_1,...,w_H`, ciascun arco di livello k
pesa `w_k`; la misura pesata è

`d_w(x,y) = (sum(w[ℓ+1:|x|])+sum(w[ℓ+1:|y|]))/(2sum(w[1:H]))`,
dove i limiti rappresentano livelli matematici inclusivi (non slice Python).

Per esempio `C/02` e `C/02/AA` condividono due livelli, H=3 e
distanza uniforme 1/6. La normalizzazione usa 2H (o il doppio della
somma dei pesi), limite teorico che non cambia dopo aver osservato
nuove coppie nello stesso blocco. Se si confrontano separatamente
coppie diverse nel calcolatore, H può cambiare; confronti che devono
condividere la stessa scala vanno quindi eseguiti in un unico blocco.

Per H fissato queste sono metriche d'albero sui percorsi e
pseudometriche sulle istanze che condividono un percorso. Quando tutti
i percorsi sono foglie alla stessa profondità la Rada è anche
un'ultrametrica. Su nodi interni la disuguaglianza ultrametrica non
è generalmente vera. Simple Matching è 0 per percorsi uguali e 1
per percorsi diversi, anche se uno è prefisso dell'altro.

Nel solo calcolatore di due percorsi è inoltre disponibile, come scelta
predefinita, la dissimilarità di Wu–Palmer (complemento della similarità):
`hierarchy_wu_palmer`, con formula

`d_WP(x,y) = (|x|+|y|-2ℓ)/(|x|+|y|)`.

Il denominatore è positivo perché i due percorsi sono non vuoti. La
dissimilarità è nulla per percorsi identici e vale 1 se il loro unico
antenato comune è la radice. Per `C/02` e `C/02/AA` si ottiene 1/5;
quando le profondità dei percorsi sono uguali coincide con Rada
normalizzata sulla loro profondità. Non occorre scegliere H.
Il calcolatore conserva i tre confronti gerarchici precedenti; questa
aggiunta non modifica il catalogo delle misure del CSV o del trainer.

Nel CSV una colonna può contenere l'intero percorso, con separatore
dichiarato (/, |, >). In alternativa si possono raggruppare colonne
di categoria e dichiararne l'ordine dalla radice alla foglia; in tal
caso una cella mancante rimane un dato ignoto e l'intero percorso
della riga viene escluso nelle coppie coinvolte solo dopo conferma.
Non si deduce un nodo interno da un valore mancante. I pesi di livello
sono parametri espliciti, separati da ; nell'interfaccia, e non sono
appresi dal trainer.

Esempio di blocco del trainer (stesso contratto nel fallback JS):
```json
{
  "id": "gerarchia", "label": "Classificazione",
  "vectors": [["Animali","Mammiferi"], ["Animali","Mammiferi","Felini"]],
  "candidateMeasures": ["hierarchy_matching", "hierarchy_rada", "hierarchy_rada_weighted"],
  "hierarchyWeights": [3,2,1],
  "scaling": "none"
}
```

La versione pesata va richiesta esplicitamente; con pesi uniformi è
ridondante. I dataset demo esistenti non vengono modificati.
