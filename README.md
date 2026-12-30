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
└── 04_hydra_serpent_3heads/
    ├── sculpt_hydra_serpent.py        # Escultor ofidio de 3 cabezas (396k verts, veneno)
    ├── animate_hydra_serpent.py       # Animación Hydra_Hiss_Strike (3 cabezas independientes)
    ├── run_sculptor.bat
    └── ver_animacion.bat
```

## Créditos e Inspiración
Pipeline de texturizado (`AO → Roughness`), pinceles procedurales de piel, *Cloth soft-tissue* y *Slime VFX* inspirados en los tutoriales de **FxForge (Albin Thorburn)**, reimplementados de forma 100% procedural en Python para Blender 5.1+.
