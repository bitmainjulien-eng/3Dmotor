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

## 🚗 Véhicules VAG Intégrés (Modélisation Hybride CAO + Blender 4.0 Classe A `.GLB`)

1. **Audi A5 Coupé (Typ 8T / B8) — 2.7 V6 TDI 190 ch Automatique (2009, CAMA / CGKA — Plateforme MLB)**
   - **Carrosserie Classe A Blender 4.0 (`models/audi_a5_8t_blender.glb`)** : surfaces Catmull-Clark subdivisées aux cotes exactes Walter de Silva (`4,625 m × 1,854 m × 1,372 m`), calandre Singleframe nid d'abeille/egg-crate chromée, phares Bi-Xénon trapézoïdaux à vague diurne **14 LED**, feux arrière LED horizontaux, passages de roue fermés + fond plat aérodynamique, jantes concaves 18" S-Line 5 doubles branches + 20 boulons M14×1,5 dévissables via `InstancedMesh`, habitacle Coupé 2+2 complet.
   - **Groupe motopropulseur complet** : bloc V6 90° fonte CGI, vilebrequin forgé 4 paliers, 6 bielles et 6 pistons animés, 2 culasses DOHC 24V, 4 AAC, 4 chaînes de distribution arrière, réservoir 65 L en selle + pompe G6 + filtre gazole 5 µm, pompe HP Bosch CP4 (1 800 bar), 6 injecteurs piézo CRI3, 6 bougies céramique Bosch Duraterm, turbo Garrett GTB1756VK VGT, pompe DA Servotronic, cache acoustique V6 TDI.
   - **Boîte Automatique Multitronic 0AW (VL381 — 8 rapports Tiptronic)** : modes **`P / R / N / D / S`** + palettes séquentielles **`− / +` (`M1..M8`)**, variateur continu animé en 3D (flasques coniques mobiles, chaîne acier LuK, embrayage multidisque humide, cliquet de blocage mécanique en `P` et unité mécatronique J217).
   - **Laboratoire Chimique & Thermodynamique 3D (`⚗ Réactions Chimiques`)** : nuages moléculaires 3D et cinétique en direct — combustion Diesel ($\text{4 C}_{12}\text{H}_{23} + \text{71 O}_2 \rightarrow \text{48 CO}_2 + \text{46 H}_2\text{O}$), thermique Zeldovich $\text{NO}_x$ & inertage EGR, catalyse d'oxydation DOC ($\text{Pt/Pd}$), piégeage et **régénération thermique active à 620°C des suies FAP SiC** ($\text{C} + \text{O}_2 \rightarrow \text{CO}_2$), changement de phase R134a et électrochimie Redox batterie AGM ($\text{PbO}_2/\text{Pb}/\text{H}_2\text{SO}_4$).

2. **Volkswagen Golf VI GTI (Typ 5K) — 2.0 TSI 210 ch DSG6 (2009, EA888 CCZB — Plateforme PQ35)**
   - **Architecture transversale avant** : 4 cylindres Turbo 16V, chaîne latérale droite, bobines rouges GTI, turbo BorgWarner K03, boîte automatique double embrayage **DSG6 DQ250 (`P / R / N / D / S / M1..M6`)**, réactions chimiques essence ($\lambda = 1,00$, catalyseur 3 voies $\text{Pt/Pd/Rh}$) et jantes 18" Detroit CSG Boolean (`models/vw_golf6_gti_blender.glb`).

3. **Audi R8 5.2 FSI V10 Quattro (Typ 42) — 525 ch (`models/audi_r8_v10_blender.glb`)**
   - Supercar 56 pièces modélisée à 100 % sous Blender 4.0 : V10 FSI central arrière sous vitrine panoramique, châssis Audi Space Frame, sideblades carbone Sigma, double triangulation Magnetic Ride et freins carbone-céramique 380 mm.

## 🛠️ Régénérer ou Modifier les Modèles 3D avec Blender 4.0

Consultez le skill dédié [`.agents/skills/blender-car-modeling/SKILL.md`](./.agents/skills/blender-car-modeling/SKILL.md) ou lancez directement :
```bash
blender --background --factory-startup --python scripts/blender/generate_vag_fleet.py
```
