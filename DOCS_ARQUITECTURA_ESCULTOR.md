# Arquitectura Técnica del Escultor Procedural de Criaturas (Blender 5.1+)

Este documento detalla cómo funciona internamente el motor de esculpido procedural, qué problemas clásicos de Blender headless resuelve y cómo extenderlo para diseñar nuevas especies de monstruos.

---

## 1. Mapa de Articulaciones Compartido (`build_joint_map`)

El secreto para que el **esculpido**, los **accesorios (ojos, dientes, babas)** y el **Armature Rig** encajen al milímetro es una única tabla paramétrica `J` de coordenadas 3D (`mathutils.Vector`) en escala métrica real:

- **Convención de ejes:**
  - `-Y`: Frente (hacia la cámara).
  - `+Y`: Atrás (espalda / cola).
  - `+X`: Izquierda de la criatura (`L`), reflejada simétricamente a `-X` (`R`).
  - `+Z`: Arriba (suelo exacto en `Z = 0.0`).
- Todos los músculos, extremidades, cuencas oculares, anclajes de colmillos y cabezas/colas de huesos se derivan de `J`. Si cambias `scale`, `shoulder_width`, `rib_arm_scale` o `hood_width`, **el esqueleto se adapta automáticamente**.

---

## 2. Esculpido Volumétrico Sólido (`BMeshSculptor` + Voxel Remesh)

En lugar de usar *Metaballs* (que tienden a desconectar dedos finos o dejar extremidades con bultos tipo "salchicha") o simular trazos ciegos de pincel en Sculpt Mode, utilizamos:

1. **Lofts Spline Catmull-Rom con Transporte Paralelo (`BMeshSculptor.add_loft`):**
   - Interpola curvas suaves con secciones circulares u ovaladas `(rx, ry)` para esculpir cada grupo muscular independiente (deltoides en 3 cabezas, bíceps, braquial, tríceps en herradura, braquiorradial, cuádriceps en 3 cabezas, isquiotibiales, gemelos en diamante, tendón de Aquiles, costillas, dedos con falanges y nudillos).
   - Evita torsiones de malla gracias al marco de transporte paralelo (`rotation_difference`).
2. **Fusión estilo ZBrush DynaMesh (`REMESH` en modo `VOXEL`):**
   - Con `voxel_size ≈ 0.0052 – 0.0056 m` fusiona todos los volúmenes en una única malla **watertight** de ~260,000–275,000 vértices en menos de 3 segundos.
   - Se aplica un pase controlado de `SMOOTH` (4 iteraciones, factor `0.45`) para fundir las costuras musculares sin perder definición anatómica.

---

## 3. Tallado Analítico SDF y Esculpido High-Poly en NumPy

Manipular 270k vértices en un bucle puro de Python tardaría decenas de segundos; con `foreach_get` / `foreach_set` + **NumPy vectorizado** tarda **~1.5 segundos**:

1. **Tallado de cavidades por SDF analítico:**
   - **Cuencas oculares abiertas:** proyecta cada vértice sobre el eje de mirada de cada ojo (`gaze`) y empuja la piel frontal hacia el fondo de la cuenca, manteniendo párpados gruesos alrededor del globo ocular.
   - **Cavidad bucal / garganta y surco craneal:** empujan la geometría con máscaras gaussianas 3D para crear profundidad real detrás de los colmillos.
2. **Pinceles procedurales vectorizados:**
   - **Crease Brush (Curvatura Laplaciana):** calcula el promedio de vecinos por arista (`np.add.at`) y su producto escalar con la normal; profundiza valles cóncavos (entre costillas, músculos y placas) y afila crestas convexas.
   - **Muscle Striations:** ruido 3D anisotrópico deformado por coordenadas para simular fibras musculares y tendones.
   - **Voronoi Crackle / Chitin Scales 3D (`F2 - F1`):** replica en 3D sin costuras UV el pincel de piel/escamas del tutorial de FxForge, con `protect_mask` para proteger puntas de garras, dientes y cuencas.

---

## 4. Sistema Procedural de Babas / Slime (`create_procedural_slime_system`)

Introducido en la v4 (`03_crested_stalker_vfx`):

- **Hilos elásticos de saliva en boca (`MouthSlime`):** cada hebra conecta un anclaje en la encía/colmillo superior (`u = 0.0`) con su opuesto inferior (`u = 1.0`), con perfil en reloj de arena (más grueso en los extremos, hilo finísimo en el centro).
  - Sus vértices se vinculan al rig con pesos `Head = 1 - u` y `Jaw = u`, por lo que **al abrirse la mandíbula durante el rugido, la saliva se estira físicamente sin romperse**.
- **Filamentos colgantes con gotitas (`BodySlime`):** hebras colgantes con gota terminal (*teardrop*) ancladas a los huesos de la mandíbula, pecho, axilas y manos.
- **Shader de fluido viscoso:** `Transmission Weight = 0.95`, `IOR = 1.38`, `Roughness = 0.02`, `Coat Weight = 1.0`.

---

## 5. Retopología Watertight, UVs Limpias y Baking en Cycles

Lecciones clave aprendidas y estabilizadas en Blender 5.1.2:

- **Por qué evitamos `QuadriFlow` en dedos ultra-finos:** `QuadriFlow` suele colapsar o invertir extremidades delgadas y falla si existe el mínimo elemento no-manifold. Usamos un **`LowVoxel` simétrico (`0.0102 – 0.0108 m`) + `keep_largest_shell`** (BFS en BMesh para descartar micro-islas flotantes), que produce ~65k–72k quads 100% limpios, simétricos y sin un solo dedo roto.
- **Por qué evitamos motas negras en UVs:** `uv.smart_project(angle_limit=radians(78), island_margin=0.003)` genera islas grandes continuas, combinado con `bake.margin = 16` en Cycles (`1536×1536`, `AO` 24 muestras + `NORMAL` tangente 12 muestras).
- **Compatibilidad Blender 5.1:**
  - `normals_make_consistent(inside=False)` (no `outside=True`).
  - Video MP4 mediante `image_settings.media_type = 'VIDEO'` + `ffmpeg.format = 'MPEG4'`, `codec = 'H264'`.
  - En Principled BSDF usar `Coat Weight`, `Subsurface Weight`, `Subsurface Scale`, `Transmission Weight` y `ShaderNodeMix` (`data_type='RGBA'` / `'VECTOR'`).

---

## 6. Shaders VFX Avanzados

1. **Truco `AO → ColorRamp → Roughness`:** convierte el mapa de Ambient Occlusion en un mapa de humedad biológica (pliegues y cavidades mojados con `Roughness ≈ 0.06–0.11`, crestas externas más secas `0.36–0.56`).
2. **Brillo Húmedo Roto ("Broken Specularity", v4):** multiplica el AO por ruido FBM de manchas húmedas y controla también `Coat Weight`, creando reflejos aceitosos cinematográficos en lugar de un brillo plástico uniforme.
3. **Bioluminiscencia Dinámica (`AbyssalHound`):** utiliza un nodo `ShaderNodeValue` nombrado `BioPulseStrength` multiplicando venas Voronoi distorsionadas × `(1 - AO)` (solo dentro de costillas y hendiduras), con keyframes sincronizados a la curva de respiración y gruñido.

---

## 7. Rigging, Tejido Blando (`Cloth_Pin`) y Animación Procedural

- **Armature + Automatic Weights:** el modificador `Armature` se coloca en índice `0` antes del `RenderSubsurf`.
- **Anclajes rígidos GLB-safe:** ojos, dientes superiores y lengua/dientes inferiores se skinnean por *Vertex Group* directo (`Head` / `Jaw`), garantizando deformación limpia en cualquier motor de juegos.
- **Soft-Tissue Cloth (`Cloth_Pin`, v4):** genera pesos `1.0` en zonas óseas/rígidas y `0.68–0.88` en zonas blandas (papada, pecho, abdomen) y deja el modificador `SoftTissue_Cloth` listo para activar y bakear en Blender.
- **Solver FK de Anclaje al Suelo (`clamp_paw_to_ground`, cuadrúpedo):** en cada frame ajusta iterativamente las articulaciones de las 3 patas de apoyo para clavar su altura mundial en `Z = 0.055 m` mientras la 4ª pata realiza un levantamiento asimétrico.
- **Render de video rápido:** renderiza el bucle de 120 frames en **EEVEE** (`RenderSubsurf = 0`, ~0.4 s/frame, ~50 s totales) con **`use_motion_blur = True`** en v4, y restaura Cycles + Subsurf para guardar el `.blend`.

---

## 8. Cómo Crear una Criatura Nueva

1. Duplica cualquiera de las 3 carpetas (`01_`, `02_` o `03_`).
2. Ajusta el diccionario `CREATURE_PARAMS` al inicio del archivo `sculpt_*.py` (escala, número de espinas/costillas, semilla, ancho de hombros o capucha).
3. Modifica `build_joint_map(P)` para cambiar proporciones o añadir extremidades/colas/alas.
4. Ejecuta `run_sculptor.bat` para generar `.blend`, `.glb`, texturas bakeadas, 4 renders Cycles y el video MP4 en bucle.
