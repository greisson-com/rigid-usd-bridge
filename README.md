# Rigid USD Bridge · 0.1.0-preview.1

Convert a trusted local OpenUSD assembly to static, individually addressable mesh parts. Read the result with NumPy, or place it in an Ashen Core scene. The exported asset is data; opening it does not require OpenUSD or a simulation runtime. This is an independent developer preview, not an official Ashen release or a general USD importer.

**Built by Mauricio Longo with AI assistance by Tony.**

Copyright 2026 Mauricio Longo. [Apache License 2.0 for the software](LICENSE.txt) · [Credits](NOTICE). Software provided as is. Dependencies and input assets keep their own terms.

## Transfer · three OpenUSD assets, one pick-and-place

[![A robot reaches for a red can, grips it and sets it down on the blue station](examples/transfer/preview.jpg)](examples/transfer/)

**[Five-shot edit](https://raw.githubusercontent.com/greisson-com/rigid-usd-bridge/main/examples/transfer/transfer.mp4)** · **[Continuous wide shot](https://raw.githubusercontent.com/greisson-com/rigid-usd-bridge/main/examples/transfer/transfer-wide.mp4)** · [Try the conversion and see the credits](examples/transfer/)

Two 10-second views of the same motion. The bridge converted the meshes and recorded the joint frames. Separate animation and rendering code supplied the movement, camera work, lighting and finishes.

Featuring the **Standard Bots Core** arm, **Robotiq 2F-140** gripper and **NVIDIA** beverage can, adapted from [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) assets.

## Try it without a model

Extract the ZIP into a fresh directory. No installation into an engine checkout is needed. The converter uses `pxr` and NumPy. Tested on Windows with the Python environment bundled with Blender 5.3.0 (OpenUSD 26.8). Blender hosts Python; no `bpy` import or Blender scene conversion is involved. The optional adapter requires a separate [Ashen Core 0.1.0rc6](https://github.com/nkieswetter/ashen-engine/releases/tag/v0.1.0rc6) environment. No executables or dependencies are bundled.

Open PowerShell in the extracted directory containing the scripts. Set `$blender` to your trusted Blender executable. This check builds a synthetic hinged panel in a temporary folder, converts it and checks units, hierarchy, joint frames, indexed UVs, face materials, purpose filtering and overwrite refusal. It does not need Ashen, a GPU render or any downloads.

```powershell
$tools = (Get-Location).Path
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$tools/check_usd.py"
if ($LASTEXITCODE -ne 0) { throw 'Check failed' }
```

Expect a line starting `PASS USD scale`. The skipped marker is intentional.

## Convert an assembly

Use only **trusted** stages, references, payloads and resolver environments. Disabling Blender auto-execution is not a sandbox. Set `$rootLayer` to the absolute path of the root USD file and `$out` to a **new** output directory. Keep the package layout intact so relative references resolve. Do not use a component layer if you need the entire assembly.

```powershell
& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$tools/export_usd.py" -- $rootLayer $out
if ($LASTEXITCODE -ne 0) { throw 'Conversion failed; do not use partial output' }
```

Review USD warnings and the skipped paths. Missing references can produce partial geometry even after a successful exit. Verify scale, part count, appearance and rights against the original. Use a fresh output path on retries.

- `asset.json`: version 1, Z-up right-handed metres, composed prim paths as IDs, nearest transformable parents, local matrices, parts and placeholder materials keyed by binding path.
- `vertices.bin`: little-endian float32 triangles, expanded XYZ, normal XYZ, optional UV. SHA-256 checks detect damage, not malicious input.
- `stage.json`: joint endpoint paths and local frames, enable flags, revolute axes and degree limits (null means unbounded), original metres per unit and omitted visible non-mesh boundables. Informational; no automatic rig is built.

## Use the result

In Python with this directory on the import path, set `folder` to the converted output path. The first block needs only NumPy. Use the second with the separate Ashen interpreter.

```python
from asset import Asset
model = Asset(folder)
world = model.world()
print(len(world), 'nodes;', sum(len(n['parts']) for n in model.nodes.values()), 'parts')
```

```python
from ashen_core import Scene
from ashen_view import Placement
scene = Scene()
assembly = Placement(model, scene)
# An optional pose replaces local matrices by exact prim path.
# Example: lift the first top-level node 10 cm, without modifying the asset.
key = next(k for k in model.order if model.nodes[k]['parent'] is None)
local = model.rest[key].copy()
local[2, 3] += 0.10
assembly.set_pose({key: local})
assembly.set_pose()  # reset
```

Matrices multiply parent × local on column vectors. The joint graph may differ from the transform hierarchy. Compute any desired world poses separately, then express each relative to its transform parent. No animation clip is produced. The reader also accepts compatible version 1 clips from other tools.

## Scope of this preview

- Z-up, default time and selected variants. Visible default/render meshes only. Supply triangles or convex quads with subdivision set to `none`, no holes, authored face-varying normals and optionally face-varying `st`. Convexity is assumed. Other mesh conventions may fail conversion. Point instancers, curves and analytic shapes are not translated.
- Material names and UVs survive where supported. **Surfaces display neutral grey by default.** The optional adapter uses opaque constant materials, not textures, MDL or shader graphs. A custom `resolve` callback can map material descriptions to Ashen materials.
- No animation sampling, deformation, motion planning, simulation, constraint solving or collision filtering beyond purpose and visibility. Not for safety-critical use. No GPU model checks or special GPU features are required by the converter. No claim of cross-platform or GPU compatibility beyond the configuration tested.
