# Kolibration — Piano di progetto

> Add-on per Kodi che guida la calibrazione di luminosità, contrasto, colore,
> nitidezza e overscan di un TV, in SDR e HDR, con pattern di test generati dal
> progetto stesso (verificati con un triplo controllo) e, in opzione, con set di
> pattern gratuiti di terze parti scaricati su richiesta.
>
> Kodi® è un marchio registrato della XBMC Foundation. Questo progetto non è
> affiliato né approvato dalla XBMC Foundation.

Stato: **Fase 0 — fondamenta** · Ultimo aggiornamento: 2026-12-06

---

## 1. Obiettivi e perimetro

**Dentro il perimetro**

- Calibrazione "a occhio", senza strumenti: luminosità (livello del nero),
  contrasto (livello del bianco), colore e tinta, nitidezza, overscan.
- Verifiche: catena dei livelli video (range limitato/pieno), rampe di grigio
  (gamma e banding), saturazione, uniformità, clipping e tone mapping in HDR.
- SDR (BT.709) e HDR10 (BT.2020 + PQ). HLG come obiettivo secondario.
- Procedura guidata passo-passo con istruzioni specifiche per ciascun TV di
  riferimento, e una modalità libera per scegliere il singolo pattern.
- Interfaccia in italiano e inglese.

**Fuori dal perimetro (per ora)**

- Calibrazione strumentale (bilanciamento del bianco a 2/20 punti, CMS, gamma
  misurata). I pattern a finestra per la misura verranno comunque generati, così
  da poterli usare in futuro con una sonda e un software come HCFR.
- Dolby Vision: lo supporta solo il TV LG e richiede profili e catene di
  riproduzione dedicati.
- HDR10+ con metadati dinamici: lo supporta solo il Samsung; possibile fase
  futura.

## 2. Contesto verificato

### 2.1 Kodi

- Ultima versione stabile: **Kodi 21.3 "Omega"** (13 dicembre 2025).
- **Kodi 22 "Piers"** è in fase di release candidate (RC1 del 10 ottobre 2026);
  porta Python 3.13 e FFmpeg 8.
- Piattaforma di sviluppo e prova: LibreELEC 12.2.1 con Kodi 21.
- **Obiettivo**: API di Kodi 21 (Python 3), con prove anche su Kodi 22 RC e
  finale.
- Kodi ha già, in Impostazioni → Sistema → Display, una sezione
  "Calibrazione" che copre solo la geometria (overscan, rapporto pixel,
  posizione sottotitoli). Colore e livelli non sono coperti.

### 2.2 Marchio "Kodi"

La policy dei marchi della XBMC Foundation vieta l'uso della parola "Kodi" nel
nome degli add-on e dei repository di add-on non ospitati nel repository
ufficiale. Quindi:

- nome visualizzato dell'add-on: **Kolibration**;
- id dell'add-on: **`plugin.video.kolibration`**;
- repository GitHub: **`mspinolo/Kolibration`**; se in futuro si pubblica anche
  un repository di add-on installabile da Kodi, il suo nome non conterrà "Kodi";
- nel README e nell'add-on va riportata la nota sul marchio.

### 2.3 TV di riferimento

| | Samsung The Frame 2019 (LS03R) | LG OLED evo G6 48" 2026 (OLED48G66LS) |
|---|---|---|
| Tecnologia | QLED (LCD VA, retroilluminazione edge, nessun local dimming) | OLED |
| Risoluzione | 3840×2160 | 3840×2160, fino a 165 Hz |
| Formati HDR | HDR10, HDR10+, HLG | Dolby Vision, HDR10, HLG (no HDR10+) |
| Picco HDR indicativo | ~450 cd/m² (finestra 10%, misura RTINGS) | molto più alto (dato da misurare) |
| Modalità consigliata di partenza | Film / Movie, tonalità colore Caldo 2 | Filmmaker Mode (o Cinema) |

Formati HDR comuni ai due TV: **HDR10 e HLG**. È qui che si concentra la parte
HDR.

Implicazioni pratiche:

- **Samsung**: il picco HDR basso rende cruciali i pattern di clipping e tone
  mapping (il TV deve "comprimere" le luci alte). Per avere 4K HDR a 10 bit
  sull'ingresso HDMI va attivata l'opzione "HDMI UHD Color" / "Input Signal
  Plus" sulla porta usata (nome esatto da verificare sul menu del TV). Il
  livello del nero HDMI va abbinato al range di uscita di Kodi.
- **LG**: per calibrare vanno disattivati Dynamic Tone Mapping e le elaborazioni
  "AI"; l'opzione HGiG o il tone mapping statico vanno valutati con i pattern di
  clipping. Anche qui il "Livello del nero" HDMI va abbinato a Kodi.
- Le istruzioni della procedura guidata avranno un **profilo per TV** (nomi dei
  menu, valori di partenza, avvertenze) più un profilo "generico".

### 2.4 Hardware Kodi

Da definire: su quale dispositivo gira LibreELEC. La capacità di uscire in HDR10
e HLG via HDMI, e la gestione di range e profondità colore, dipendono
dall'hardware e dal driver. Va verificato nella Fase 1.

## 3. Scelte tecniche chiave

### 3.1 I pattern sono video, non immagini

Le immagini in Kodi passano dalla pipeline grafica dell'interfaccia
(ridimensionamento, conversione di range, luminosità SDR in HDR) e non sono
affidabili per la calibrazione. Tutti i pattern sono **file video** riprodotti
in loop dal player video:

- SDR: H.264 High, 8 bit 4:2:0, BT.709, range limitato (16–235).
- HDR10: HEVC Main10, 10 bit 4:2:0, BT.2020 non costante, PQ (SMPTE ST 2084),
  range limitato (64–940), metadati SMPTE ST 2086 (mastering display) e
  MaxCLL/MaxFALL ripetuti in ogni IDR.
- HLG: HEVC Main10, BT.2020, ARIB STD-B67 (obiettivo secondario).

### 3.2 Risoluzione nativa

Ogni pattern viene generato in **2160p e 1080p**. Se Kodi riscala il video, i
pattern di nitidezza e overscan diventano inutili. L'add-on sceglie la versione
che corrisponde alla risoluzione di uscita corrente e avvisa se non coincide.

### 3.3 Catena dei livelli come primo passo obbligatorio

Se Kodi e il TV non concordano sul range (limitato/pieno), tutta la
calibrazione successiva è sbagliata. La procedura guidata parte sempre da un
pattern di verifica della catena (barre sotto il nero e sopra il bianco).

### 3.4 Impostazioni di Kodi che alterano l'immagine

L'add-on legge le impostazioni via JSON-RPC (`Settings.GetSettingValue`) e
avvisa se non sono neutre. Da verificare con i nomi esatti in Kodi 21/22:

- uso del range limitato (`videoscreen.limitedrange`);
- adattamento della frequenza di aggiornamento (`videoplayer.adjustrefreshrate`)
  e whitelist delle risoluzioni;
- impostazioni video del player (luminosità/contrasto dell'OSD di Kodi a 50,
  stretch non lineare, metodo di scaling, deinterlacciamento);
- gestione HDR (passthrough vs tone mapping verso SDR);
- dithering, se presente sulla piattaforma.

## 4. Pattern

### 4.1 SDR (BT.709, 8 bit)

| # | Pattern | Scopo |
|---|---|---|
| S1 | Catena dei livelli: barre lampeggianti 1–15 e 236–254 | Verificare che Kodi non tagli sotto il nero / sopra il bianco |
| S2 | Clipping del nero (stile PLUGE), barre 12–25 su fondo 16 | Regolare la **luminosità** |
| S3 | Clipping del bianco, barre 230–254, anche per canale R/G/B | Regolare il **contrasto** e verificare il clipping per canale |
| S4 | Barre colore 75% + versione per filtro blu / modalità "solo blu" | Verificare **colore** e **tinta** |
| S5 | Linee e griglie a 1 pixel, cerchi di zona | Regolare la **nitidezza** |
| S6 | Bordo a 1 pixel con marcatori di bordo | Verificare l'**overscan** |
| S7 | Rampa di grigio continua e a gradini (0–100%, vicino al nero 0–10%) | Gamma, banding, posterizzazione |
| S8 | Rampe di saturazione per primari e secondari | Clipping del colore |
| S9 | Campi pieni 5% e 50% grigio | Uniformità (vignettatura OLED, "effetto sporco" VA) |
| S10 | Finestre 10% di grigio (0–100% a passi del 5%) e colori 75%/100% | Misura futura con sonda |

### 4.2 HDR10 (BT.2020 + PQ, 10 bit)

| # | Pattern | Scopo |
|---|---|---|
| H1 | Catena dei livelli HDR (sotto 64 / sopra 940) | Verificare la catena a 10 bit |
| H2 | Clipping del nero PQ (gradini a pochi centesimi di cd/m²) | Luminosità in HDR |
| H3 | Clipping del bianco / tone mapping, gradini in cd/m² (100 … 10.000) | Capire dove il TV taglia o comprime le luci alte |
| H4 | H3 in più varianti di metadati (es. mastering 1000 e 4000 cd/m²) | Vedere come il TV usa i metadati statici |
| H5 | Barre colore ITU-R BT.2111 (PQ, range limitato) | Riferimento standard |
| H6 | Rampa di grigio e gradini PQ | Banding e tracciamento EOTF a occhio |
| H7 | Gamut: tasselli BT.709 e P3 dentro BT.2020 | Verificare la gestione del gamut |
| H8 | Finestre 10% in cd/m² | Misura futura con sonda |

### 4.3 HLG (secondario)

Barre ITU-R BT.2111 HLG, clipping del bianco, rampa di grigio.

## 5. Generatore di pattern e triplo controllo

### 5.1 Generatore

- Cartella `tools/patterngen/` del repository, in Python (numpy) + ffmpeg,
  x264, x265.
- Ogni pattern è descritto da una **specifica dichiarativa** (YAML/JSON) con
  geometria e valori di codice attesi per ogni regione.
- Il generatore produce i fotogrammi direttamente in Y'CbCr con matrici e
  quantizzazione esatte (BT.709, BT.2020 NCL, BT.2100). I bordi delle regioni
  cadono su coordinate pari, così il sottocampionamento 4:2:0 non mescola la
  crominanza all'interno delle regioni.
- I pattern lampeggianti usano un'animazione semplice (circa 1 Hz).
- Clip brevi (10–30 s) riprodotte in loop dall'add-on.
- I pattern generati sono distribuiti come allegati delle release GitHub, non
  dentro lo zip dell'add-on (troppo pesanti).

Nota sulla codifica: la codifica lossless di x264/x265 produce profili (es.
High 4:4:4 Predictive) che i decoder hardware dei lettori spesso non
supportano. Si userà una codifica lossy ad altissima qualità, compatibile con
l'hardware, e si verificherà che **l'interno di ogni regione** venga decodificato
con i valori esatti (vedi 5.2).

### 5.2 Triplo controllo (più verifica sul campo)

Ogni pattern deve superare tre controlli automatici indipendenti, eseguiti in
locale e in GitHub Actions a ogni modifica, più una verifica sul TV.

1. **Controllo 1 — matematica e specifiche.**
   I valori attesi vengono ricalcolati da un'implementazione di riferimento
   indipendente (libreria `colour-science`) e confrontati con quelli del
   generatore: conversioni di matrice, quantizzazione, EOTF/OETF inverse PQ e
   HLG (cd/m² → valore di codice). Dove esistono tabelle pubblicate (valori
   delle barre ITU-R BT.2111, quantizzazione BT.709/BT.2100) il confronto è
   anche con quelle. Test con `pytest`.
2. **Controllo 2 — bitstream decodificato.**
   Il file codificato viene decodificato in formato grezzo, senza scaling né
   conversioni, e ogni pixel interno di ogni regione viene confrontato con il
   valore atteso: tolleranza **zero** all'interno, bordi esclusi e riportati a
   parte. Il controllo si ripete con un secondo decoder indipendente.
3. **Controllo 3 — metadati e conformità.**
   Con `ffprobe` e `mediainfo` si verificano primari, funzione di trasferimento,
   matrice, range, profilo/livello, profondità di bit, sottocampionamento,
   frame rate e, in HDR, i metadati ST 2086 e MaxCLL/MaxFALL presenti in ogni
   IDR.
4. **Verifica sul campo (manuale).**
   Riproduzione in Kodi su LibreELEC su entrambi i TV: catena dei livelli,
   riconoscimento HDR da parte del TV, confronto visivo con i pattern
   equivalenti di un set indipendente (es. AVS HD 709). Esito annotato in
   `docs/VALIDATION.md`.

Un pattern che fallisce anche un solo controllo non entra nella release.

## 6. Download opzionale di set di terze parti

| Set | Contenuto | Note sulla licenza |
|---|---|---|
| AVS HD 709 | SDR Rec.709 | Gratuito; permesso di ridistribuzione non esplicito → solo download dalla fonte originale |
| Set HDR10 "Mehanik" (AVS Forum) | HDR10 | Gratuito; come sopra |
| tfb-video (test.full.band) | SDR/HDR10 | GPL-3.0; da valutare cosa pubblica già pronto |

Regole:

- nessun set di terze parti viene incluso nel repository o nell'add-on;
- il download parte solo su richiesta esplicita dell'utente, dopo aver mostrato
  la fonte e la nota sulla licenza;
- ogni set ha nel manifest URL, dimensione e hash SHA-256; il file viene
  verificato dopo il download;
- in alternativa l'utente indica una cartella locale o di rete (NAS) che
  contiene il set già scaricato;
- URL, hash e mappatura dei file sui passi della procedura guidata vanno
  verificati nella Fase 6.

## 7. Architettura dell'add-on

- **Tipo**: `plugin.video.kolibration` (`xbmc.python.pluginsource`,
  `provides: video`).
- **Navigazione libera**: categorie → pattern, con descrizione/istruzioni nel
  campo trama.
- **Procedura guidata**: preparazione del TV → catena dei livelli → luminosità →
  contrasto → colore/tinta → nitidezza → overscan → verifiche → riepilogo.
  SDR e HDR10 sono due percorsi separati.
- **Manifest dei pattern** (JSON): id, file per risoluzione, formato,
  istruzioni (chiavi di stringa localizzate), fonte, licenza, SHA-256.
- **Gestore dei pacchetti**: scarica e verifica il pacchetto dei pattern del
  progetto dalle release GitHub, e i set esterni opzionali; li salva in
  `special://profile/addon_data/plugin.video.kolibration/` oppure usa una
  cartella scelta dall'utente.
- **Riproduzione**: `xbmc.Player` con ripetizione del singolo elemento
  (JSON-RPC `Player.SetRepeat`).
- **Istruzioni**: `WindowXMLDialog` mostrato prima del pattern e richiamabile
  durante la riproduzione (tasto Info); nascosto durante l'osservazione.
- **Profili TV**: Samsung The Frame 2019, LG G6 2026, generico.
- **Controllo impostazioni**: lettura via JSON-RPC (sezione 3.4).
- **Riepilogo**: i valori impostati sul TV a ogni passo possono essere annotati
  e salvati per TV e modalità (SDR/HDR).
- **Localizzazione**: `resource.language.en_gb` e `resource.language.it_it`,
  nessuna stringa scritta direttamente nel codice.

## 8. Struttura del repository (prevista)

```
Kolibration/
├── README.md
├── LICENSE                ← GPL-3.0
├── docs/
│   ├── PLAN.md            ← questo documento
│   ├── VALIDATION.md      ← esiti della verifica sul campo
│   └── tv-profiles/       ← note e menu per ciascun TV
├── plugin.video.kolibration/
│   ├── addon.xml
│   ├── default.py
│   ├── resources/
│   │   ├── lib/
│   │   ├── language/
│   │   ├── skins/default/1080i/
│   │   └── patterns.json
├── tools/
│   └── patterngen/
│       ├── specs/
│       └── ...
├── tests/
└── .github/workflows/
```

## 9. Fasi

| Fase | Contenuto | Risultato |
|---|---|---|
| **0** | Repository, piano, licenza | Questo documento |
| **1** | Prove sul campo: hardware Kodi, uscita HDR10/HLG, range; pochi pattern SDR e HDR10 di prova sui due TV; annotare i menu dei TV | Catena confermata, `docs/tv-profiles/` |
| **2** | Generatore SDR + triplo controllo + CI | Pacchetto SDR verificato |
| **3** | Scheletro dell'add-on: manifest, navigazione, loop, istruzioni, IT/EN | Add-on installabile da zip |
| **4** | Procedura guidata, profili TV, controllo impostazioni di Kodi, riepilogo | Percorso SDR completo |
| **5** | Generatore HDR10 (+ HLG) + triplo controllo + prove sui TV | Percorso HDR completo |
| **6** | Download opzionale dei set di terze parti | Gestore dei set esterni |
| **7** | Rifinitura, icona, release, eventuale repository installabile | Versione 1.0 |

## 10. Rischi

| Rischio | Mitigazione |
|---|---|
| L'hardware Kodi non esce in HDR10/HLG o converte il range | Verifica in Fase 1 prima di scrivere codice HDR |
| Codifica lossy altera i valori | Controllo 2 a tolleranza zero sull'interno delle regioni |
| Kodi riscala il video | Pattern a 1080p e 2160p, avviso se la risoluzione non coincide |
| Licenze dei set esterni | Solo download su richiesta dalla fonte originale |
| Differenze Kodi 21 → 22 | Prove su entrambe le versioni |
| Nomi dei menu dei TV cambiano con gli aggiornamenti firmware | Profili TV in file di dati separati, facili da aggiornare |

## 11. Decisioni prese

| Data | Decisione |
|---|---|
| 2026-12-06 | TV di riferimento: Samsung The Frame 2019 e LG OLED48G66LS (G6 2026) |
| 2026-12-06 | SDR e HDR10 (HLG secondario); Dolby Vision e HDR10+ esclusi per ora |
| 2026-12-06 | Pattern generati dal progetto con triplo controllo; set esterni solo in download opzionale |
| 2026-12-06 | Interfaccia in italiano e inglese |
| 2026-12-06 | Nome add-on "Kolibration", id `plugin.video.kolibration` (policy marchi Kodi) |
| 2026-12-06 | Obiettivo Kodi 21 "Omega", compatibilità con Kodi 22 "Piers" |
| 2026-12-06 | Repository `mspinolo/Kolibration`, licenza GPL-3.0 (aggiunta da Michele) |

## 12. Domande aperte

- Su quale hardware gira LibreELEC 12.2.1?
- Taglia del Samsung The Frame 2019 (43" e 49" hanno pannello a 60 Hz).
- Sonda colorimetrica disponibile, ora o in futuro?
- Licenza dei pattern generati: restano sotto GPL-3.0 come il resto del
  repository, oppure una licenza dedicata ai contenuti (es. CC0 o CC BY 4.0)?
