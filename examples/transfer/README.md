# Transfer

[![Three frames from Transfer: approach, grip and release](preview.jpg)](https://raw.githubusercontent.com/greisson-com/rigid-usd-bridge/main/examples/transfer/transfer.mp4)

Watch the **[five-shot edit](https://raw.githubusercontent.com/greisson-com/rigid-usd-bridge/main/examples/transfer/transfer.mp4)** for the finger movement, or the **[fixed wide shot](https://raw.githubusercontent.com/greisson-com/rigid-usd-bridge/main/examples/transfer/transfer-wide.mp4)** to follow the entire transfer without a cut. Both are silent 10-second MP4s, 1920 × 1080, 30 fps. If the browser downloads the file, open it in a local video player.

## Credits and changes

Built by Mauricio Longo with AI assistance by Tony. Thank you to the teams who made their models available. Each link below points to the exact source revision used in both films and the preview.

| Creator and source | Adaptation for the film | Converted triangles |
| --- | --- | ---: |
| [Standard Bots · Core](https://huggingface.co/datasets/standardbots/simready-core/tree/456dc1397e969780ec5a40c6c21f3c764d9e3906/standardbots_core) | Converted the arm, changed its finishes and animated its six axes. | 778,784 |
| [Robotiq · 2F-140](https://huggingface.co/datasets/Robotiq-Official/simready-assets/tree/c7fa7615a353ebac03990208cbc2aa57426f4c48/Robotiq_2F_140) | Used the flat fingertips and parallel grip, changed finishes, added a mounting spacer and animated the linkage. | 50,716 |
| [NVIDIA · food_beverage_can_n01](https://huggingface.co/datasets/nvidia/simready-assets/tree/653d91e182011f357cf1644013cc94ddf194d349/food_beverage_can_n01) | Triangulated and animated the can. Used the supplied label texture and UV coordinates with new lighting and shading. | 4,476 |

The three source packages are licensed under [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) and provided [without warranty](https://creativecommons.org/licenses/by/4.0/legalcode.en#s5). The repository's Apache software license does not apply to the films, preview or underlying models. Keep the source credits, license and change information with the example. No affiliation or endorsement is implied.

Inspired by [NVIDIA's SimReady pick-and-place example](https://huggingface.co/blog/nvidia/simready-assets-robot-pick-and-place). Rendered using [Ashen Core 0.1.0rc6](https://github.com/nkieswetter/ashen-engine/releases/tag/v0.1.0rc6), part of Ashen Engine by Nick, with a separate studio rendering extension.

## Try the conversion

The bridge exports **three static assemblies**, not a ready-to-play movie. The example below reproduces the conversion step. The original models are not bundled. Download the three package folders linked above, including all referenced files, into one directory. Keep their original names and folder structure. If you use Git LFS, make sure the actual assets are present rather than pointer files.

Follow the [setup and trust precautions](../../README.md). In PowerShell, start in the repository root. Set `$blender` to your Blender executable, `$source` to the directory containing all three packages, and `$dest` to a new output path outside the repository.

```powershell
$tools = (Get-Location).Path
$layers = [ordered]@{
    arm  = 'standardbots_core/core/standardbots_core.usd'
    hand = 'Robotiq_2F_140/simready_usd/Robotiq_2F_140.usda'
    can  = 'food_beverage_can_n01/simready_usd/sm_food_beverage_can_n01_01.usd'
}
foreach ($part in $layers.Keys) {
    $rootLayer = Join-Path $source $layers[$part]
    $out = Join-Path $dest $part
    & $blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$tools/export_usd.py" -- $rootLayer $out
    if ($LASTEXITCODE -ne 0) { throw "Failed to convert $part" }
}
```

Check each output directory for `asset.json`, `vertices.bin` and `stage.json`. With the pinned models we got **833,976 triangles** in total. The converter skipped one grasp marker curve and two cylindrical dowel pins. OpenUSD reported legacy material-binding warnings on the gripper; the material IDs resolved. The [reader and optional adapter](../../README.md#use-the-result) let you inspect and pose the parts. Expect neutral grey materials by default.

## From the assemblies to the film

The source joint frames let us place the gripper at the wrist. We measured the can across the grasp at 67.24 mm, then closed the 140 mm opening to fit. The can stayed fixed relative to the gripper during the carry. Both versions use the same performance.

The motion, studio set, texture sampling, lighting and camera edits were created separately and are not part of the converter. This is a directed animation, not a physics simulation or a robot-control example.
