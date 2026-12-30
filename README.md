# 3Dmotor — Jumeau Numérique CAO 3D Automobile (WebGL / Three.js PBR)

🌐 **Site en ligne (GitHub Pages)** : **https://bitmainjulien-eng.github.io/3Dmotor/**

Application web autonome en **un seul fichier [`index.html`](./index.html)** sans aucune étape de build (HTML5 / CSS3 / ES6+ / Three.js `0.170.0` ESM via `importmap`), offrant un jumeau numérique 3D temps réel, démontable vis par vis, filtrable style **ETKA** et simulé sur banc d'essai avec valise de diagnostic **OBD-II / VCDS**.

---

## ✏️ Comment faire des modifications facilement par la suite (3 méthodes)

Chaque modification enregistrée (*commit*) sur la branche `main` de ce dépôt met **automatiquement à jour le site en ligne en ~30 secondes** (aucune compilation, aucun serveur à redémarrer).

### 1. Sans toucher au code 3D — via [`custom-config.json`](./custom-config.json) (directement sur GitHub)
Ouvrez [`custom-config.json`](./custom-config.json) sur GitHub, cliquez sur l'icône crayon **Edit this file (✏️)**, modifiez les options souhaitées puis cliquez sur **Commit changes** :
- `"defaultVehicle"` : `"audi_a5_8t_27tdi_2009"` ou `"vw_golf6_gti_20tsi_2009"` (véhicule chargé à l'ouverture).
- `"defaultPaint"` : code couleur hexadécimal au démarrage (ex. `"#b91c1c"` ou `null` pour la teinte d'origine).
- `"startInXRay"` : `true` ou `false` (démarrer directement en mode Radiographie X-Ray).
- `"startEngineRunning"` : `true` ou `false` (démarrer moteur tournant).
- `"extraPaintSwatches"` : ajoutez de nouvelles teintes carrosserie dans la barre supérieure (`{ "name": "...", "hex": "#..." }`).
- `"partOverrides"` : modifiez le nom, la référence OEM, le matériau, le couple de serrage ou la description de n'importe quelle pièce par son identifiant (`id`).
- `"customVehicles"` : ajoutez directement des véhicules complets au format Blueprint `.JSON` (générables en 1 clic depuis le bouton **`⬇ Exemples .GLTF/.JSON`** du site).

### 2. En langage naturel — via Antigravity
Ce dépôt GitHub (`bitmainjulien-eng/3Dmotor`) est rattaché à votre projet Antigravity : ouvrez simplement une conversation dans ce projet et demandez en français n'importe quelle évolution (*« Ajoute une Audi RS5 V8 4.2 FSI »*, *« Modifie l'interface »*, *« Ajoute de nouveaux codes défauts VCDS »*). Antigravity pousse sur `main` et votre site public est mis à jour immédiatement.

### 3. À la volée dans le navigateur — Import CAO `.GLB / .GLTF / .JSON`
Depuis le site en ligne, cliquez sur **`⬆ Importer (.GLB/.GLTF/.JSON)`** en haut à droite pour charger instantanément n'importe quel modèle 3D externe avec éclatement radial automatique, arborescence et démontage pièce par pièce.

---

## 🚗 Véhicules VAG Intégrés

1. **Audi A5 Coupé (Typ 8T / B8) — 2.7 V6 TDI 190 ch (2009, CAMA / CGKA — Plateforme MLB)**
   - **Groupe motopropulseur longitudinal avant** : bloc V6 90° fonte CGI, vilebrequin forgé 4 paliers, 6 bielles et 6 pistons animés, 2 culasses DOHC 24 soupapes, 4 arbres à cames, carter d'huile + pompe + crépine.
   - **Distribution arrière 4 chaînes Simplex** (côté volant moteur bi-masse, spécificité V6 TDI B8) avec pignons, patins-guides et tendeurs hydrauliques.
   - **Injection & Suralimentation** : pompe HP Bosch CP4 (1800 bar), Common Rail G/D, 6 injecteurs piézo CRI3 avec brides et vis Torx, turbo Garrett GTB1756VK VGT logé dans le V, intercooler frontal, EGR + refroidisseur, FAP/DPF et double sortie gauche.
   - **Boîte 6 rapports animée (`R, N, 1..6`)** avec baladeurs de synchronisation coulissants, pignonnerie interne, différentiel et cardans avant.
   - **6 circuits 3D (`TubeGeometry`) à flux animés** : électrique/CAN (batterie AGM dans le coffre, ECU Bosch EDC17, phares Bi-Xénon + vague LED DRL, feux stop/clignotants), climatisation R134a HP/BP, refroidissement LDR G12++, lubrification, freinage ESP (disques ventilés 320/300 mm, étriers actifs, trains multibras 5 bras, direction Servotronic, 4 roues S-Line + 20 boulons M14×1,5 dévissables individuellement via `InstancedMesh`).
   - **Carrosserie Coupé subdivisée bicubique Catmull-Rom** avec habitacle S-Line détaillé et nuancier de teintes OEM VAG.

2. **Volkswagen Golf VI GTI (Typ 5K) — 2.0 TSI 210 ch (2009, EA888 CCZB — Plateforme PQ35)**
   - **Architecture transversale avant** : 4 cylindres en ligne Turbo 16V, chaîne de distribution latérale droite, bobines d'allumage crayons rouges GTI, turbo BorgWarner K03, boîte double embrayage **DSG6 DQ250**, jantes 18" Detroit + 20 boulons démontables, double échappement séparé G/D et carrosserie berline compacte à double liseré rouge GTI.
