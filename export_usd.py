# Rigid USD Bridge | Project direction: Mauricio Longo | AI-assisted implementation
# SPDX-FileCopyrightText: 2026 Mauricio Longo
# SPDX-License-Identifier: Apache-2.0

"""Trusted local static OpenUSD stages -> neutral rigid assets. Run in Blender's pxr environment."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from pxr import Usd, UsdGeom as G, UsdPhysics as P, UsdShade as S, Gf


def joint_record(p, scale):
    j = P.Joint(p)
    ends = []
    for i in '01':
        bodies = p.GetRelationship('physics:body'+i).GetTargets()
        if len(bodies) > 1:
            raise ValueError('Multiple joint targets')
        pos = p.GetAttribute('physics:localPos'+i).Get()
        rot = p.GetAttribute('physics:localRot'+i).Get()
        m = np.eye(4)
        m[:3,:3] = np.array(Gf.Matrix3d(Gf.Quatd(rot).GetNormalized())).T
        m[:3,3] = np.array(pos)*scale
        ends.append(dict(body=str(bodies[0]) if bodies else None, frame=m.tolist()))
    record = dict(type=p.GetTypeName(), ends=ends, enabled=j.GetJointEnabledAttr().Get())
    if p.IsA(P.RevoluteJoint):
        hinge = P.RevoluteJoint(p)
        record['axis'] = hinge.GetAxisAttr().Get()
        limits = (hinge.GetLowerLimitAttr().Get(), hinge.GetUpperLimitAttr().Get())
        record['degrees'] = [v if np.isfinite(v) else None for v in limits]
    return record


def corners(mesh, scale):
    counts = np.asarray(mesh.GetFaceVertexCountsAttr().Get())
    if (not np.isin(counts, [3,4]).all() or mesh.GetSubdivisionSchemeAttr().Get() != 'none'
            or len(mesh.GetHoleIndicesAttr().Get() or [])):
        raise ValueError(f'Expected non-subdivided triangles or convex quads: {mesh.GetPath()}')
    ids = np.asarray(mesh.GetFaceVertexIndicesAttr().Get())
    points = np.asarray(mesh.GetPointsAttr().Get())
    if counts.sum() != len(ids) or ids.min() < 0 or ids.max() >= len(points):
        raise ValueError('Invalid mesh indexing')
    if mesh.GetNormalsInterpolation() != 'faceVarying':
        raise ValueError('Expected face-varying normals')
    normals = np.asarray(mesh.GetNormalsAttr().Get())
    if normals.shape != (len(ids),3) or np.any(np.linalg.norm(normals, axis=1)<1e-8):
        raise ValueError('Bad normals')
    cols = [points[ids]*scale, normals]
    uv = G.PrimvarsAPI(mesh).GetPrimvar('st')
    if uv and uv.HasValue():
        coords = np.asarray(uv.ComputeFlattened())
        if uv.GetInterpolation() != 'faceVarying' or coords.shape != (len(ids),2):
            raise ValueError('Expected face-varying st pairs')
        cols.append(coords)
    data = np.column_stack(cols).astype('<f4')
    if not np.isfinite(data).all():
        raise ValueError('Nonfinite geometry')
    start = np.cumsum(counts)-counts
    faces = np.r_[np.arange(len(counts)), np.where(counts==4)[0]]
    tri = start[faces,None]+[0,1,2]
    tri[len(counts):,1:] += 1
    if mesh.GetOrientationAttr().Get() == 'leftHanded':
        tri = tri[:,::-1]
    return data[tri], faces


def export(src, dest):
    stage = Usd.Stage.Open(str(Path(src).resolve()))
    scale = G.GetStageMetersPerUnit(stage)
    if G.GetStageUpAxis(stage) != 'Z' or not np.isfinite(scale) or scale <= 0:
        raise ValueError('Expected Z-up stage with positive units')
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=False)
    cache = G.XformCache()
    nodes, world, materials, blocks, joints, omitted = {}, {}, {}, {}, {}, []

    def binding(prim):
        mat = S.MaterialBindingAPI(prim).ComputeBoundMaterial()[0]
        mid = str(mat.GetPath()) if mat else '-'
        materials.setdefault(mid, dict(base=[.45]*3, roughness=.55, metallic=0., fallback=True))
        return mid

    with (dest/'vertices.bin').open('xb') as buf:
        for p in Usd.PrimRange.Stage(stage, Usd.TraverseInstanceProxies()):
            path = str(p.GetPath())
            if p.IsA(P.Joint):
                joints[path] = joint_record(p, scale)
            if not p.IsA(G.Xformable):
                continue
            parent = p.GetParent()
            while parent and str(parent.GetPath()) not in nodes:
                parent = parent.GetParent()
            key = str(parent.GetPath()) if parent else None
            m = np.array(cache.GetLocalToWorldTransform(p)).T.copy()
            m[:3,3] *= scale
            world[path] = m
            local = np.linalg.solve(world[key], m) if key else m
            node = nodes[path] = dict(name=p.GetName(), parent=key, local=local.tolist(), parts=[],
                                      rigid=p.HasAPI(P.RigidBodyAPI), kind=p.GetTypeName())
            if not p.IsA(G.Boundable):
                continue
            im = G.Imageable(p)
            if im.ComputePurpose() not in ('default','render') or im.ComputeVisibility() == 'invisible':
                continue
            if not p.IsA(G.Mesh):
                omitted.append(path)
                continue
            data, faces = corners(G.Mesh(p), scale)
            slots = np.full(len(faces), -1)
            mids = []
            for subset in S.MaterialBindingAPI(p).GetMaterialBindSubsets():
                idx = np.asarray(subset.GetIndicesAttr().Get())
                if subset.GetElementTypeAttr().Get() != 'face' or np.any((idx<0)|(idx>=len(slots))) or np.any(slots[idx]!=-1):
                    raise ValueError('Bad or overlapping material faces')
                slots[idx] = len(mids)
                mids.append(binding(subset.GetPrim()))
            if (slots==-1).any():
                slots[slots==-1] = len(mids)
                mids.append(binding(p))
            for i, mid in enumerate(mids):
                rows = data[slots[faces]==i].reshape(-1, data.shape[-1])
                if not len(rows):
                    continue
                raw = rows.tobytes()
                digest = sha256(raw).hexdigest()
                if digest not in blocks:
                    blocks[digest] = dict(offset=buf.tell(), shape=rows.shape)
                    buf.write(raw)
                node['parts'].append([digest,mid])
    doc = dict(version=1, axes='Z-up RH metres', nodes=nodes, materials=materials, blocks=blocks)
    meta = dict(version=1, joints=joints, omitted=omitted, metresPerUnit=scale)
    for name, obj in [('asset',doc),('stage',meta)]:
        (dest/(name+'.json')).write_text(json.dumps(obj,allow_nan=False,indent=1),encoding='utf8')
    print(dest,len(nodes),'nodes',len(blocks),'blocks',len(joints),'joints; skipped:',omitted)


if __name__ == '__main__':
    export(*sys.argv[sys.argv.index('--')+1:])
