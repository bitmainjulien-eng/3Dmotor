# 3Dmotor — Jumeau Numérique CAO 3D Automobile (WebGL / Three.js PBR)

Application web autonome en **un seul fichier [`index.html`](./index.html)** sans aucune étape de build (HTML5 / CSS3 / ES6+ / Three.js `0.170.0` ESM via `importmap`), offrant un jumeau numérique 3D temps réel, démontable vis par vis, filtrable style **ETKA** et simulé sur banc d'essai avec valise de diagnostic **OBD-II / VCDS**.

## Véhicules VAG Intégrés

1. **Audi A5 Coupé (Typ 8T / B8) — 2.7 V6 TDI 190 ch (2009, CAMA / CGKA — Plateforme MLB)**
   - **Groupe motopropulseur longitudinal avant** : bloc V6 90° fonte CGI, vilebrequin forgé 4 paliers, 6 bielles et 6 pistons animés, 2 culasses DOHC 24 soupapes, 4 arbres à cames, carter d'huile + pompe + crépine.
   - **Distribution arrière 4 chaînes Simplex** (côté volant moteur bi-masse, spécificité V6 TDI B8) avec pignons, patins-guides et tendeurs hydrauliques.
   - **Injection & Suralimentation** : pompe HP Bosch CP4 (1800 bar), Common Rail G/D, 6 injecteurs piézo CRI3 avec brides et vis Torx, turbo Garrett GTB1756VK VGT logé dans le V, intercooler frontal, EGR + refroidisseur, FAP/DPF et double sortie gauche.
   - **Boîte 6 rapports animée (`R, N, 1..6`)** avec baladeurs de synchronisation coulissants, pignonnerie interne, différentiel et cardans avant.
   - **6 circuits 3D (`TubeGeometry`) à flux animés** : électrique/CAN (batterie AGM dans le coffre, ECU Bosch EDC17, phares Bi-Xénon + vague LED DRL, feux stop/clignotants), climatisation R134a HP/BP, refroidissement LDR G12++, lubrification, freinage ESP (disques ventilés 320/300 mm, étriers actifs, trains multibras 5 bras, direction Servotronic, 4 roues S-Line + 20 boulons M14×1,5 dévissables individuellement via `InstancedMesh`).
   - **Carrosserie Coupé subdivisée bicubique Catmull-Rom** avec habitacle S-Line détaillé et nuancier de teintes OEM VAG.

2. **Volkswagen Golf VI GTI (Typ 5K) — 2.0 TSI 210 ch (2009, EA888 CCZB — Plateforme PQ35)**
   - **Architecture transversale avant** : 4 cylindres en ligne Turbo 16V, chaîne de distribution latérale droite, bobines d'allumage crayons rouges GTI, turbo BorgWarner K03, boîte double embrayage **DSG6 DQ250**, jantes 18" Detroit + 20 boulons démontables, double échappement séparé G/D et carrosserie berline compacte à double liseré rouge GTI.

## Fonctionnalités Clés

- **Vues éclatées multi-modes** : curseur continu `0% → 100%` selon les vecteurs d'assemblage réels + 6 presets caméra/calques.
- **Atelier & Visserie `InstancedMesh`** : sélection, fiche technique VAG (référence OEM, matériau, couple de serrage en Nm), dévissage rotatif et extraction axiale vers le plateau d'établi, isolation 360°, mode fantôme et radiographie X-Ray.
- **Coupe 4-Temps & Combustion (720°)** : visualisation thermodynamique synchronisée par cylindre (admission, compression, cônes de pulvérisation piézo / détente, échappement).
- **Console OBD-II / VCDS (VAG-COM)** : 8 blocs de mesure temps réel + simulateur d'injection de pannes DTC réelles (`P2015`, `P0087`, `P0299`, `P2463`, `P0016`, `P0301`) avec mode dégradé ECU, acoustique moteur altérée et localisation 3D clignotante de l'organe en défaut.
- **Architecture Multi-Véhicules Extensible** : importateur universel `.GLB / .GLTF / .JSON` et générateur intégré de fichiers d'exemple CAO.

## Utilisation

Ouvrez directement `index.html` via un serveur HTTP statique (ex. `python3 -m http.server 8080`) ou via GitHub Pages.
