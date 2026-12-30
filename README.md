# 3Dmotor — Jumeau Numérique CAO 3D Automobile (WebGL / Three.js PBR)

🌐 **Site en ligne (Google Cloud Run — HTTPS actif 24/7)** : **https://motor3d-56586970900.us-east1.run.app**

Application web autonome en **un seul fichier [`index.html`](./index.html)** (servie en production par [`server.js`](./server.js) sur Node.js 22 avec compression Gzip), offrant un jumeau numérique 3D temps réel, démontable vis par vis, filtrable style **ETKA** et simulé sur banc d'essai avec valise de diagnostic **OBD-II / VCDS**.

---

## ✏️ Comment faire des modifications facilement par la suite

1. **Via Antigravity (le plus simple — en français)** :
   Ce dépôt GitHub (`bitmainjulien-eng/3Dmotor`) et le projet Google Cloud (`.firebaserc` → `gen-lang-client-0043288305`, service `motor3d` dans `us-east1`) sont préconfigurés. Ouvrez une discussion dans ce projet Antigravity et demandez n'importe quelle modification (*« Ajoute une nouvelle voiture »*, *« Change la couleur par défaut »*, *« Modifie l'interface »*) : Antigravity met à jour le code et redéploie `npm run deploy` en ~15 secondes sur la même URL publique.

2. **Via [`custom-config.json`](./custom-config.json) + `npm run deploy`** :
   Modifiez [`custom-config.json`](./custom-config.json) pour personnaliser sans toucher au code 3D :
   - `"defaultVehicle"` : `"audi_a5_8t_27tdi_2009"` ou `"vw_golf6_gti_20tsi_2009"`.
   - `"defaultPaint"` : teinte hexadécimale au démarrage (ex. `"#b91c1c"` ou `null`).
   - `"startInXRay"` / `"startEngineRunning"` : `true` ou `false`.
   - `"extraPaintSwatches"` : teintes carrosserie additionnelles dans la barre supérieure.
   - `"partOverrides"` : surcharge des fiches techniques VAG/OEM et couples de serrage.
   - `"customVehicles"` : ajout de véhicules complets au format Blueprint `.JSON`.
   Puis lancez `npm run deploy` pour publier instantanément sur https://motor3d-56586970900.us-east1.run.app.

3. **Directement en ligne dans le navigateur — Import CAO `.GLB / .GLTF / .JSON`** :
   Depuis https://motor3d-56586970900.us-east1.run.app, cliquez sur **`⬆ Importer (.GLB/.GLTF/.JSON)`** en haut à droite pour charger instantanément n'importe quel modèle 3D externe.

---

## 🚗 Véhicules VAG Intégrés

1. **Audi A5 Coupé (Typ 8T / B8) — 2.7 V6 TDI 190 ch (2009, CAMA / CGKA — Plateforme MLB)**
   - **Groupe motopropulseur longitudinal avant** : bloc V6 90° fonte CGI, vilebrequin forgé 4 paliers, 6 bielles et 6 pistons animés, 2 culasses DOHC 24 soupapes, 4 arbres à cames, carter d'huile + pompe + crépine.
   - **Distribution arrière 4 chaînes Simplex** (côté volant moteur bi-masse) avec pignons, patins-guides et tendeurs hydrauliques.
   - **Injection & Suralimentation** : pompe HP Bosch CP4 (1800 bar), Common Rail G/D, 6 injecteurs piézo CRI3 avec brides et vis Torx, turbo Garrett GTB1756VK VGT dans le V, intercooler frontal, EGR + refroidisseur, FAP/DPF et double sortie gauche.
   - **Boîte 6 rapports animée (`R, N, 1..6`)**, coupe thermodynamique 4-temps (720°), 6 circuits `TubeGeometry` animés, 4 roues S-Line + 20 boulons M14×1,5 dévissables via `InstancedMesh`, carrosserie Coupé subdivisée Catmull-Rom et habitacle S-Line.

2. **Volkswagen Golf VI GTI (Typ 5K) — 2.0 TSI 210 ch (2009, EA888 CCZB — Plateforme PQ35)**
   - **Architecture transversale avant** : 4 cylindres en ligne Turbo 16V, chaîne de distribution latérale droite, bobines rouges GTI, turbo BorgWarner K03, boîte **DSG6 DQ250**, jantes 18" Detroit + 20 boulons démontables et carrosserie berline compacte GTI.
