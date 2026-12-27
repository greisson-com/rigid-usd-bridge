# Rigid USD Bridge | Project direction: Mauricio Longo | AI-assisted implementation
# SPDX-FileCopyrightText: 2026 Mauricio Longo
# SPDX-License-Identifier: Apache-2.0

"""Adapter for Ashen Core rc6. Opaque constant materials only, no texture sampling."""
import numpy as np
from ashen_core import Material, Mesh


def constant_material(desc):
    # Invert the piecewise sRGB transfer in Ashen Material.linear_rgb.
    values = np.clip(desc['base'], 0, 1)
    srgb = np.where(values <= .0031308, 12.92*values, 1.055*values**(1/2.4)-.055)
    rgb = np.rint(srgb*255).astype(int)
    return Material('#'+''.join(f'{c:02x}' for c in rgb),
                    roughness=desc['roughness'], metallic=desc['metallic'])


class Placement:
    """One pose per placement. Shared Mesh data; each part keeps its own transform."""
    def __init__(self, asset, scene, resolve=constant_material):
        self.asset = asset
        self.bindings = {}
        self.materials = {mid:resolve(mat) for mid,mat in asset.materials.items()}
        meshes = {k:Mesh(b[:,:3], b[:,3:6]) for k,b in asset.blocks.items()}
        for k in asset.order:
            items = self.bindings[k] = []
            for digest, mid in asset.nodes[k]['parts']:
                items.append(scene.add(meshes[digest], self.materials[mid]))
        self.set_pose()

    def set_pose(self, pose=None, root=None):
        transforms = self.asset.world(pose, root)
        for k, items in self.bindings.items():
            m = transforms[k]
            for item in items:
                # The renderer uses inverse transpose for normals. Do not decompose
                # nested nonuniform scale, shear, or mirrored transforms into Euler angles.
                item.position = m[:3,3].copy()
                item.transform = m[:3,:3].copy()
        return transforms
