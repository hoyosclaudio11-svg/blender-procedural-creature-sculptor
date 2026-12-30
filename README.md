# Blender Procedural Creature Sculptor Suite (Blender 5.1+)

Pipeline completo de **esculpido anatómico procedural, texturizado VFX, baking en Cycles, rigging, babas/slime elásticos, simulación de tejido blando (`Cloth`) y animación en bucle** escrito 100% en Python (`bpy` + `bmesh` + `numpy`) para **Blender 5.1.2+**.

Construye criaturas 3D listas para **VFX/Cine en Blender** y para **motores de videojuegos (Godot / Unity vía `.glb`)** en menos de 3 minutos por criatura sin modelar nada a mano.

---

## Criaturas Incluidas

### 1. Monstruo Alienígena de 4 Brazos (`01_alien_monster_4arms`)
- **Anatomía:** 2 brazos superiores masivos + **2 brazos inferiores más pequeños saliendo de las costillas**, 16 dedos largos articulados con nudillos, musculatura de múltiples cabezas (deltoides 3 cabezas, bíceps/tríceps, cuádriceps 3 cabezas, gemelos en diamante), 6 ojos vidriosos obsidiana y mandíbula vertical partida con 30+ colmillos curvos entrelazados.
- **Shader:** Piel orgánica carmesí-oscuro húmeda con el truco `AO → ColorRamp → Roughness` + Subsurface Scattering rojizo + micro-bump `Ridged Multifractal`.
- **Animación (`Idle_Breathing_Predator`, 120 frames @ 24 fps):** Respiración visceral en bucle (`Breathing` Shape Key) + gruñido abriendo la mandíbula (`Mouth_Snarl`) + balanceo pesado de brazos superiores y agitación tipo mantis en los brazos inferiores.

| Close-Up Facial | Cuerpo Completo 3/4 | Pose de Acción |
|---|---|---|
| ![Alien Close-Up](docs/images/01_alien_closeup.png) | ![Alien Full](docs/images/01_alien_front34.png) | ![Alien Posed](docs/images/01_alien_posed.png) |

---

### 2. Bestia Cuadrúpeda Depredadora Abisal (`02_abyssal_hound_quadruped`)
- **Anatomía:** Sabueso depredador cuadrúpedo blindado (~3.4 m de largo), cráneo con cuernos barridos, mandíbula articulada abierta con **44 colmillos** (4 caninos de sable) y lengua bífida, 6 ojos brillantes con iris eléctrico, **11 espinas dorsales**, 4 patas digitígradas musculosas con garras largas y **cola látigo segmentada (1.35 m)** terminada en arpón.
- **Shader:** Quitina obsidiana húmeda con **venas bioluminiscentes cian** concentradas en costillas y pliegues (`AO` invertido), con pulso de emisión animado sincronizado a la respiración y al gruñido.
- **Animación (`Idle_Stalk_Abyssal`, 120 frames @ 24 fps):** Solver FK de anclaje al suelo por frame (mantiene **3 patas clavadas en `Z = 0`**) mientras **levanta asimétricamente una sola pata delantera** al gruñir, abre la mandíbula, enciende las venas cian y azota la cola látigo con onda viajera en 6 huesos.

| Close-Up Cabeza | Perfil Completo | Gruñido + Levantamiento de 1 Pata |
|---|---|---|
| ![Abyssal Head](docs/images/02_abyssal_head.png) | ![Abyssal Side](docs/images/02_abyssal_side.png) | ![Abyssal Snarl](docs/images/02_abyssal_snarl.png) |

---

### 3. Crested Stalker VFX Pro (`03_crested_stalker_vfx`)
- **Anatomía:** Criatura VFX de 2.26 m con **cresta/capucha craneal triangular ancha (~84 cm)** con surcos óseos radiales profundos, boca rugiente con mandíbula articulada, barbillones laterales, 46 colmillos y 4 brazos (2 largos + 2 brazos delanteros cortos de agarre).
- **Sistema de Babas / Slime Procedural:** **14 hilos elásticos de saliva** tendidos entre mandíbula superior e inferior (con pesos graduados `Head ↔ Jaw` para **estirarse solos al rugir**) + **18 filamentos colgantes con gotitas** en boca, axilas, pecho y garras (`Transmission = 0.95`, `IOR = 1.38`).
- **Shader VFX de "Humedad Rota":** Parches de rugosidad aceitosa mezclados con `AO` para generar reflejos duros cinematográficos sobre piel marrón-oliva oscuro / carmesí.
- **Tejido Blando (`Cloth_Pin`) + Motion Blur:** Grupo de vértices `Cloth_Pin` y modificador `SoftTissue_Cloth` preconfigurados para jiggle en garganta/pecho/abdomen, más animación `Roar_Strike_VFX` renderizada con **`Motion Blur` real**.

| Busto Hero + Babas | Cuerpo Completo 3/4 | Rugido + Zarpazo (Motion Blur) |
|---|---|---|
| ![Stalker Bust](docs/images/03_stalker_bust.png) | ![Stalker Full](docs/images/03_stalker_front34.png) | ![Stalker Roar](docs/images/03_stalker_roar.png) |

---

### 4. Hidra Serpiente de 3 Cabezas (`04_hydra_serpent_3heads`)
- **Anatomía:** Cuerpo ofidio masivo enroscado en el suelo (~4.5 m de largo) con placas ventrales abdominales, espinas dorsales, cola elevada en arpón y tronco musculoso que se trifurca en **3 cuellos sinuosos independientes con capuchas de cobra desplegadas** y **3 cabezas de víbora-dragón** (Central Alfa + Izquierda y Derecha en alturas asimétricas).
- **Detalles VFX:** Escamas en diamante esculpidas en NumPy (**396k vértices** high-poly), **6 ojos ámbar de reptil**, **3 pares de grandes colmillos venenosos curvos** + dientes secundarios, **3 lenguas bífidas rojas** e **hilos elásticos de veneno verde-dorado** que se estiran al abrir cada mandíbula.
- **Shader de Víbora Iridiscente:** Escamas dorsales verde-esmeralda muy oscuro / obsidiana con transición automática a vientre ocre dorado + brillo húmedo roto.
- **Animación (`Hydra_Hiss_Strike`, 120 frames @ 24 fps con Motion Blur):** Balanceo ofidio en "8" desfasado en las **3 cabezas** (12 huesos de cuello), mordisco rápido de la Cabeza Central Alfa, silbidos alternados en las laterales, expansión de las 3 capuchas (`Hiss_Hood_Flare`) y cascabeleo de la cola.

| Tríada de Cabezas | Hidra Enroscada | Ataque Alfa (Motion Blur) |
|---|---|---|
| ![Hydra Triad](docs/images/04_hydra_triad.png) | ![Hydra Full](docs/images/04_hydra_coiled.png) | ![Hydra Strike](docs/images/04_hydra_strike.png) |

---

### 5. Pack de 5 Mini-Jefes de RPG de Acción — Edición AAA v2.2 (`05_rpg_miniboss_pack`)
Colección completa de **5 mini-jefes 100% distintos entre sí** construidos sobre el motor compartido **`rpg_boss_core.py` v2.0 AAA** con esculpido **275k–523k vértices**, tallado de cuencas **SDF**, mapas **Cycles 2048×2048 (AO + Normal)** + micro-bump `RIDGED_MULTIFRACTAL`, humedad rota, capas VFX dedicadas (babas/veneno/lava, garras de obsidiana, cadenas/grilletes oxidados, harapos fúnebres, luces internas), **suelo húmedo de arena de basalto**, animación en bucle (120f @ 24fps con Motion Blur) y exportación `.blend` + `.glb` + `.mp4`:

1. **Tejedora del Abismo (`boss_01_arachnid.py`, 475k verts):** Arácnido acorazado con placas imbricadas en las 8 patas, 16 garras curvas de obsidiana, colmillos venenosos, 8 ojos en cuencas SDF, gotas de veneno animadas y abdomen bioluminiscente (`Boss_Arachnid_Threat`).
2. **Coloso de Magma (`boss_02_magma_golem.py`, 523k verts):** Titán de 2.85 m de basalto fracturado con fisuras de lava multi-temperatura controladas por `AO`, 18 espinas de obsidiana espejo, 14 hilos de lava goteando del martillo gigante, cadenas de hierro forjado y pies volcánicos con garras (`Boss_Golem_Slam`).
3. **Guiverno de Ceniza (`boss_03_ash_wyvern.py`, 338k verts):** Dragón-guiverno de 3.6 m con cráneo SDF, cuernos anillados, 12 placas ventrales, 36 colmillos, lengua bífida, 10 hilos elásticos de saliva incandescente, membranas carmesí SSS y pies de raptor articulados con 8 talones negros (`Boss_Wyvern_WingRoar`).
4. **Leviatán Tentacular (`boss_04_kraken_horror.py`, 322k verts):** Horror abisal lovecraftiano con 120+ ventosas 3D reales en sus 6 tentáculos, 16 ganchos en los látigos frontales, doble anillo de 28 dientes radiales, barbillones orales, branquias laterales y babas oceánicas transparentes (`Boss_Kraken_Whip`).
5. **Segador Osario (`boss_05_bone_reaper.py`, 275k verts):** Demonio esquelético astado estilo Bloodborne/Elden Ring (2.65 m) con 14 vértebras individuales, 7 pares de costillas, radio+cúbito, 32 tendones resecos sangrientos, 10 jirones de sudario animado, guadañas dentadas de 0.95 m y pies articulados con garras negras + grilletes oxidados rotos (`Boss_Reaper_CrossSlash`).

| 01. Arácnido AAA | 02. Coloso de Magma AAA | 03. Guiverno AAA | 04. Leviatán AAA | 05. Segador Osario AAA |
|---|---|---|---|---|
| ![Boss 01](docs/images/05_boss01_arachnid.png) | ![Boss 02](docs/images/05_boss02_magma_golem.png) | ![Boss 03](docs/images/05_boss03_ash_wyvern.png) | ![Boss 04](docs/images/05_boss04_abyssal_kraken.png) | ![Boss 05](docs/images/05_boss05_bone_reaper.png) |
| ![Boss 01 Close-Up](docs/images/boss01_aaa_closeup.png) | ![Boss 02 Close-Up](docs/images/boss02_aaa_closeup.png) | ![Boss 03 Close-Up](docs/images/boss03_aaa_closeup.png) | ![Boss 04 Close-Up](docs/images/boss04_aaa_closeup.png) | ![Boss 05 Close-Up](docs/images/boss05_aaa_closeup.png) |

---

### 6. Escultor de Rostros Humanos Realistas — `FaceSculptorPro` (`06_face_sculptor_pro`)
Motor dedicado de **esculpido facial anatómico continuo** inspirado en el flujo profesional de **CG Boost / Jim Morren** (*Sculpt a Realistic Head in Blender*):
- **Motor de Pinceles NumPy sobre Malla Continua:** En lugar de pegar tubos sueltos, parte de un **busto Loomis continuo** (cráneo + mandíbula + cuello + hombros) y esculpe directamente con equivalentes matemáticos de los pinceles reales de Blender: `brush_grab()`, `brush_clay_strip()`, `brush_flatten()`, `brush_crease()` y escudo anti-clipping sobre párpados (`push_behind_eyeballs()`).
- **Anatomía Multi-Resolución (257k verts → 87.7k quads + Shrinkwrap + Bake 2048px):** Planos temporales/craneales, arco superciliar, puente nasal clásico, fosas nasales, labios con arco de Cupido, filtro nasal, mandíbula/mentón, esternocleidomastoideos, clavículas integradas y globos oculares con iris azul-avellana brillante.
- **Presentación Dual:** Arcilla de estudio CG Boost (rim azul frío + rim naranja cálido) **y** Shader de piel humana realista aterciopelada (SSS rojizo multi-zona, micro-poros Voronoi, cejas sutiles y labios cálidos).
- **Rig + Shape Keys + Video:** Esqueleto `Chest → Neck → Head`, Shape Keys **`Blink`** (parpadeo natural) y **`Brow_Frown`**, exportación `.blend` + `.glb` y turntable animado de 120 frames @ 24 fps. Soporta flag `--clay-only` para verificación anatómica rápida (~50 s).

| Clay 3/4 (Estudio CG Boost) | Clay Perfil | Piel Realista 3/4 | Close-Up Ojos y Poros |
|---|---|---|---|
| ![Face Clay 3/4](docs/images/06_face_clay_34.png) | ![Face Clay Profile](docs/images/06_face_clay_profile.png) | ![Face Skin 3/4](docs/images/06_face_skin_34.png) | ![Face Close-Up](docs/images/06_face_skin_closeup.png) |

---

## Arquitectura del Pipeline Procedural (7 Etapas)

```mermaid
flowchart LR
    A["1. BMesh Lofts Anatómicos<br/>(Huesos, Músculos, Garras, Crestas)"] --> B["2. Voxel Remesh Fusion<br/>(~260k-275k verts High-Poly)"]
    B --> C["3. Esculpido NumPy + SDF<br/>(Cuencas, Creases, Voronoi/Escamas)"]
    C --> D["4. Accesorios Orgánicos<br/>(Ojos, Colmillos, Lengua, Slime)"]
    D --> E["5. Cage Watertight + UVs<br/>+ Cycles Bake (AO + Normal 1.5K)"]
    E --> F["6. Shader VFX + Rig<br/>(AO→Roughness, SSS, Cloth_Pin, Shape Keys)"]
    F --> G["7. Animación en Bucle<br/>(.blend + .glb + MP4 24fps)"]
```

Consulta la guía técnica completa en [`DOCS_ARQUITECTURA_ESCULTOR.md`](DOCS_ARQUITECTURA_ESCULTOR.md) para aprender cómo funciona cada etapa y cómo crear tus propias criaturas nuevas modificando parámetros o copiando una plantilla.

---

## Requisitos y Uso Rápido

### Requisitos
- **Blender 5.1.2+** (probado en Windows 64-bit con `NumPy` incluido en el Python interno de Blender).
- No requiere add-ons externos ni descargas manuales; corre en modo `--factory-startup --background`.

### Ejecutar cualquier criatura desde terminal
```powershell
# 1. Monstruo Alienígena de 4 Brazos (Esculpido + Animación)
& "E:\blender.exe" --factory-startup --background --python "01_alien_monster_4arms/sculpt_alien_monster.py"
& "E:\blender.exe" --factory-startup --background --python "01_alien_monster_4arms/animate_alien_monster.py"

# 2. Bestia Cuadrúpeda Abisal (Esculpido + Shader Obsidiana + Animación)
& "E:\blender.exe" --factory-startup --background --python "02_abyssal_hound_quadruped/sculpt_abyssal_hound.py"
& "E:\blender.exe" --factory-startup --background --python "02_abyssal_hound_quadruped/animate_abyssal_hound.py"

# 3. Crested Stalker VFX con Babas Elásticas y Motion Blur
& "E:\blender.exe" --factory-startup --background --python "03_crested_stalker_vfx/sculpt_crested_stalker.py"
& "E:\blender.exe" --factory-startup --background --python "03_crested_stalker_vfx/animate_crested_stalker.py"

# 4. Hidra Serpiente de 3 Cabezas con Veneno Elástico y Ataque Asincrónico
& "E:\blender.exe" --factory-startup --background --python "04_hydra_serpent_3heads/sculpt_hydra_serpent.py"
& "E:\blender.exe" --factory-startup --background --python "04_hydra_serpent_3heads/animate_hydra_serpent.py"

# 5. Pack de 5 Mini-Jefes de RPG de Acción (cada script esculpe, riggea, anima y genera .glb + .mp4)
& "E:\blender.exe" --factory-startup --background --python "05_rpg_miniboss_pack/boss_01_arachnid.py"
& "E:\blender.exe" --factory-startup --background --python "05_rpg_miniboss_pack/boss_02_magma_golem.py"
& "E:\blender.exe" --factory-startup --background --python "05_rpg_miniboss_pack/boss_03_ash_wyvern.py"
& "E:\blender.exe" --factory-startup --background --python "05_rpg_miniboss_pack/boss_04_kraken_horror.py"
& "E:\blender.exe" --factory-startup --background --python "05_rpg_miniboss_pack/boss_05_bone_reaper.py"

# 6. Escultor de Rostros Humanos Realistas (FaceSculptorPro — Clay + Piel + Video MP4)
& "E:\blender.exe" --factory-startup --background --python "06_face_sculptor_pro/sculpt_realistic_head.py"
# Modo rápido solo arcilla (~50 segundos para ajustar proporciones):
& "E:\blender.exe" --factory-startup --background --python "06_face_sculptor_pro/sculpt_realistic_head.py" -- --clay-only
```

> **Nota sobre rutas en Windows:** Si instalaste Blender en otra carpeta (por ejemplo `C:\Program Files\Blender Foundation\Blender 5.1\blender.exe`), actualiza la variable `set BLENDER=...` dentro de los lanzadores `.bat`.

### Salidas generadas automáticamente en cada carpeta `output/`
- `*.blend` — Proyecto Blender listo para abrir (texturas AO/Normal empaquetadas, malla High-Poly oculta de respaldo, Rig, Shape Keys y cámara de estudio; pulsa **Espacio** para reproducir la animación).
- `*.glb` — Modelo optimizado con esqueleto, *Morph Targets* y animación embebida listo para **Godot 4** / **Unity**.
- `preview_animation_*.mp4` — Video en bucle perfecto (120 frames @ 24 fps).
- `*_AO.png`, `*_Normal.png`, `*Brush_Alpha.png` — Mapas bakeados (1536×1536) y pinceles alfa de piel/escamas listos para Sculpt Mode.

---

## Estructura del Repositorio

```text
blender-procedural-creature-sculptor/
├── README.md                          # Documentación principal y galería visual
├── DOCS_ARQUITECTURA_ESCULTOR.md      # Manual técnico del motor procedural v4
├── .gitignore                         # Ignora cachés y binarios pesados regenerables
├── docs/
│   └── images/                        # Capturas de estudio y pinceles alfa
├── 01_alien_monster_4arms/
│   ├── sculpt_alien_monster.py        # Escultor v3.3 (4 brazos, 16 dedos largos, músculos)
│   ├── animate_alien_monster.py       # Animador en bucle (respiración + 4 brazos + snarl)
│   ├── run_sculptor.bat
│   └── ver_animacion.bat
├── 02_abyssal_hound_quadruped/
│   ├── sculpt_abyssal_hound.py        # Escultor cuadrúpedo (espinas, cola látigo, 44 colmillos)
│   ├── animate_abyssal_hound.py       # Shader obsidiana + solver suelo 3 patas + 1 zarpa
│   ├── run_sculptor.bat
│   └── ver_animacion.bat
├── 03_crested_stalker_vfx/
│   ├── sculpt_crested_stalker.py      # Escultor VFX v4 (cresta triangular, slime, Cloth_Pin)
│   ├── animate_crested_stalker.py     # Animación Roar_Strike_VFX con Motion Blur real
│   ├── run_sculptor.bat
│   └── ver_animacion.bat
├── 04_hydra_serpent_3heads/
│   ├── sculpt_hydra_serpent.py        # Escultor ofidio de 3 cabezas (396k verts, veneno)
│   ├── animate_hydra_serpent.py       # Animación Hydra_Hiss_Strike (3 cabezas independientes)
│   ├── run_sculptor.bat
│   └── ver_animacion.bat
├── 05_rpg_miniboss_pack/
│   ├── rpg_boss_core.py               # Motor compartido multi-estilo (chitin/rock/dragon/flesh/bone)
│   ├── boss_01_arachnid.py            # Mini-Jefe 01: Tejedora del Abismo (Arácnido)
│   ├── boss_02_magma_golem.py         # Mini-Jefe 02: Coloso de Magma (Gólem Volcánico)
│   ├── boss_03_ash_wyvern.py          # Mini-Jefe 03: Guiverno de Ceniza (Dragón Alado)
│   ├── boss_04_kraken_horror.py       # Mini-Jefe 04: Leviatán Tentacular (Kraken Abisal)
│   ├── boss_05_bone_reaper.py         # Mini-Jefe 05: Segador Osario (Demonio Esquelético)
│   └── ver_videos_minijefes.bat       # Menú rápido para reproducir los 5 videos MP4
└── 06_face_sculptor_pro/
    ├── sculpt_realistic_head.py       # Motor FaceSculptorPro v2 (pinceles NumPy + piel + parpadeo)
    ├── run_face_sculptor.bat          # Genera busto completo (Clay + Skin + .blend + .glb + MP4)
    └── ver_busto.bat                  # Menú para ver video, abrir en Blender o ver renders
```

## Créditos e Inspiración
- **Criaturas VFX (`01`–`05`):** Texturizado (`AO → Roughness`), pinceles procedurales de piel, *Cloth soft-tissue* y *Slime VFX* inspirados en los tutoriales de **FxForge (Albin Thorburn)**.
- **Rostros Realistas (`06_face_sculptor_pro`):** Planos craneales Loomis/Asaro, progresión multi-resolución y flujo de pinceles (`Grab`, `Clay Strips`, `Flatten`, `Crease`) inspirados en **CG Boost / Jim Morren** (*Sculpt a Realistic Head in Blender*), reimplementados 100% en Python + NumPy para Blender 5.1+.
