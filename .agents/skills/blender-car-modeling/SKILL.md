---
name: blender-car-modeling
description: Modéliser, modifier ou régénérer des véhicules et organes mécaniques 3D haute précision dans Blender 4.0+ (.GLB) pour le jumeau numérique CAO 3Dmotor (surfaces Classe A Catmull-Clark, booléens CSG, nomenclature VAG/ETKA et connexion MCP locale).
---

# Modélisation Automobile CAO dans Blender 4.0+ pour `3Dmotor`

Ce skill documente le pipeline complet permettant de créer ou retoucher des carrosseries Classe A et des organes mécaniques 3D dans **Blender 4.0+** (en mode headless Python ou via **Blender MCP** en local) pour l'application [`index.html`](../../../index.html).

## 1. Convention Métrique & Axes (Blender ↔ Three.js glTF)

Le moteur `Engine3D` travaille à l'échelle **1:1 en mètres** :
- `+Z` = Avant du véhicule, `-Z` = Arrière du véhicule
- `+Y` = Haut (`Y = 0.000` correspond au sol de l'atelier sous les pneus)
- `+X` = Côté Gauche (conducteur LHD), `-X` = Côté Droit (passager)

Dans [`scripts/blender/generate_vag_fleet.py`](../../../scripts/blender/generate_vag_fleet.py), utilisez systématiquement la fonction de conversion `bco(tx, ty, tz)` :
```python
def bco(tx: float, ty: float, tz: float):
    """Convertit (X, Y-up, Z-front) Three.js vers (X, -Z, Y) Blender Z-up."""
    return (float(tx), float(-tz), float(ty))
```
Exportez toujours avec `bpy.ops.export_scene.gltf(filepath=..., export_format="GLB", export_yup=True, export_apply=True)`.

## 2. Surfaces Classe A sans Défaut de Normales ni Trous

1. **Orientation déterministe des normales (`expected_normal_t3d`)** :
   - Sur une surface ouverte (`bmesh` avant `SOLIDIFY`), `bmesh.ops.recalc_face_normals` peut inverser aléatoirement l'intérieur et l'extérieur.
   - Passez toujours le vecteur normal sortant attendu `expected_normal_t3d=(nx, ny, nz)` à `build_loft_cage(...)` (ex: `(0, 1, 0)` pour capot/pavillon, `(1, 0, 0)` pour flanc gauche, `(-1, 0, 0)` pour flanc droit, `(0, 0, 1)` pour bouclier AV, `(0, 0, -1)` pour bouclier AR).
2. **Continuité des joints de carrosserie (Shutlines 2–3 mm)** :
   - Partagez exactement les mêmes courbes frontières entre `body_engine_hood` et `body_front_fender_left/right`, puis entre l'aile, `body_coupe_door_left/right` et `body_coupe_roof_quarters`.
   - Fermez toujours les passages de roue avec `wheelhouse_liners_underbody` pour éviter toute fuite visuelle à travers les arches.
3. **Booléens CSG (`solver="EXACT"`)** :
   - Appliquez toujours un modificateur `SOLIDIFY` (`offset = -1.0`, `use_rim = True`) **avant** les découpes booléennes d'arches de roues ou de calandre `Singleframe`, avec `solver="EXACT"`, puis figez le maillage via `bake_and_remove_cutters(...)`.

## 3. Matériaux PBR Dynamiques Reconnus par `Engine3D`

Nommez vos matériaux Blender avec ces préfixes pour qu'ils se connectent automatiquement aux contrôles interactifs du site :
- `BODY_PAINT` → Lié en temps réel au nuancier de peintures métallisées/nacrées VAG OEM.
- `GLASS` → Verre feuilleté teinté `MeshPhysicalMaterial` (vitrages habitacle).
- `GLASS_CLEAR` → Polycarbonate optique transparent (glaces de phares/antibrouillards).
- `CHROME` → Chrome poli miroir (calandre Singleframe, 4 anneaux Audi, joncs de vitres).
- `DRL_LED` → Feux de jour LED (ex. vague 14 LED Walter de Silva) & lentilles Bi-Xénon pilotés par le bouton **☀ Phares / Feux**.
- `TURN_LED` → Clignotants ambre (phares, feux AR, répétiteurs de rétroviseurs) pilotés par **⚠ Clignotants**.
- `TAIL_LED` → Rubans de feux de position arrière LED.
- `BRAKE_LED` → Matrices LED de feux stop + 3e feu stop pilotés par **● Pédale Frein**.

## 4. Deux Modes d'Intégration dans `3Dmotor`

### Mode A — Greffe Haute Précision sur un `VehicleBlueprint` existant
Dans `simHooks.engineMeta.blenderGlbUrl` (ex. `./models/audi_a5_8t_blender.glb`), tout objet racine du `.GLB` portant l'**ID exact** d'une pièce enregistrée dans `PartsRegistry` remplace automatiquement son maillage procédural tout en conservant :
- sa fiche technique OEM VAG & son couple de serrage en Nm,
- son vecteur d'éclatement `explodeVec` et son démontage animé,
- la radiographie X-Ray et la surbrillance de panne OBD-II VCDS.
- Les roues centrées à `(0, 0, 0)` nommées `wheel_sline_left` / `wheel_sline_right` (ou `wheel_detroit_left` / `wheel_detroit_right`) sont greffées sur les 4 moyeux sans perdre la direction `±35°`, la rotation liée à la boîte automatique ni les **20 boulons `InstancedMesh` dévissables**.

### Mode B — Véhicule Complet Autonome 100 % Blender (`.GLB`)
Pour ajouter une nouvelle voiture complète uniquement via Blender (comme `models/audi_r8_v10_blender.glb`), préfixez chaque objet Blender (max **63 octets** par nom Blender !) selon son système CAO :
- `engine_`, `timing_`, `turbo_`, `exhaust_`, `elec_`, `phare_`, `feu_`, `ac_`, `coolant_`, `oil_`, `susp_`, `brake_`, `wheel_`, `bolt_`, `body_`.

## 5. Exécution & Connexion Blender MCP Locale

- **Régénération headless (VM / CI / local)** :
  ```bash
  blender --background --factory-startup --python scripts/blender/generate_vag_fleet.py
  ```
- **Connexion interactive à Blender Desktop via MCP (sur votre machine locale)** :
  1. Installez l'addon [`blender-mcp`](https://github.com/ahujasid/blender-mcp) dans Blender (`Edit > Preferences > Add-ons > Install`) et cliquez sur **Start MCP Server** (port `9876`).
  2. Ajoutez dans `~/.gemini/config/mcp_config.json` :
     ```json
     {
       "mcpServers": {
         "blender": {
           "command": "uvx",
           "args": ["blender-mcp"]
         }
       }
     }
     ```
