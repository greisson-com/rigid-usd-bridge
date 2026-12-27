# Rigid USD Bridge | Project direction: Mauricio Longo | AI-assisted implementation
# SPDX-FileCopyrightText: 2026 Mauricio Longo
# SPDX-License-Identifier: Apache-2.0

"""A centimetre-scale hinge, triangle, quad and two finishes. No external models."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
from pxr import Usd, UsdGeom as G, UsdPhysics as P, UsdShade as S, Sdf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from asset import Asset
from export_usd import export


def fixture(folder):
    path = folder/'sample.usda'
    stage = Usd.Stage.CreateNew(str(path))
    G.SetStageUpAxis(stage, 'Z')
    G.SetStageMetersPerUnit(stage, .01)
    base = G.Xform.Define(stage, '/Base')
    base.AddTranslateOp().Set((150,0,0))
    lid = G.Xform.Define(stage, '/Base/Lid')
    lid.AddTranslateOp().Set((0,0,20))
    for obj in [base,lid]:
        P.RigidBodyAPI.Apply(obj.GetPrim())
    joint = P.RevoluteJoint.Define(stage, '/Hinge')
    joint.CreateBody0Rel().SetTargets([base.GetPath()])
    joint.CreateBody1Rel().SetTargets([lid.GetPath()])
    joint.CreateLocalPos0Attr().Set((0,0,20))
    joint.CreateAxisAttr().Set('Y')
    joint.CreateLowerLimitAttr().Set(-10.)
    joint.CreateUpperLimitAttr().Set(85.)
    mesh = G.Mesh.Define(stage, '/Base/Lid/Panel')
    mesh.CreateSubdivisionSchemeAttr().Set('none')
    mesh.CreatePointsAttr().Set([(0,0,0),(50,0,0),(50,50,0),(0,50,0),(100,0,0)])
    mesh.CreateFaceVertexCountsAttr().Set([4,3])
    mesh.CreateFaceVertexIndicesAttr().Set([0,1,2,3,1,4,2])
    mesh.CreateNormalsAttr().Set([(0,0,1)]*7)
    mesh.SetNormalsInterpolation('faceVarying')
    uv = G.PrimvarsAPI(mesh).CreatePrimvar('st', Sdf.ValueTypeNames.TexCoord2fArray, 'faceVarying')
    uv.Set([(0,0),(1,0),(1,1),(0,1)])
    uv.SetIndices([0,1,2,3,0,1,3])
    binding = S.MaterialBindingAPI.Apply(mesh.GetPrim())
    binding.Bind(S.Material.Define(stage, '/Accent'))
    subset = binding.CreateMaterialBindSubset('panel', [0])
    S.MaterialBindingAPI.Apply(subset.GetPrim()).Bind(S.Material.Define(stage, '/Body'))
    G.Sphere.Define(stage, '/Marker')
    G.Sphere.Define(stage, '/Proxy').CreatePurposeAttr().Set('proxy')
    stage.GetRootLayer().Save()
    return path


def check(folder):
    src = fixture(folder)
    out = folder/'export'
    export(src, out)
    a = Asset(out)
    panel = a.find('Panel')
    np.testing.assert_allclose(a.world()[panel][:3,3], [1.5,0,.2])
    parts = {key:a.blocks[d] for d,key in a.nodes[panel]['parts']}
    assert parts['/Body'].shape == (6,8) and parts['/Accent'].shape == (3,8)
    np.testing.assert_allclose(parts['/Body'][:,:2]*2, parts['/Body'][:,6:])
    np.testing.assert_allclose(parts['/Accent'][:,0], [.5,1,.5])
    meta = json.loads((out/'stage.json').read_bytes())
    assert meta['omitted'] == ['/Marker']
    j = meta['joints']['/Hinge']
    assert j['axis'] == 'Y' and j['degrees'] == [-10,85]
    assert j['ends'][1]['body'] == a.find('Lid') and a.nodes[a.find('Lid')]['rigid']
    np.testing.assert_allclose(j['ends'][0]['frame'][2][3], .2)
    try:
        export(src, out)
    except FileExistsError:
        pass
    else:
        raise AssertionError('Overwriting a previous export must fail')
    print('PASS USD scale, hierarchy, joints, material groups, quads, indexed UVs, purpose and fresh output')


if __name__ == '__main__':
    with TemporaryDirectory() as tmp:
        check(Path(tmp))
