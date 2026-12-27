# Rigid USD Bridge | Project direction: Mauricio Longo | AI-assisted implementation
# SPDX-FileCopyrightText: 2026 Mauricio Longo
# SPDX-License-Identifier: Apache-2.0

"""Renderer-independent rigid asset reader. For trusted local exports, not arbitrary uploads."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np


def matrix(value):
    m = np.asarray(value, dtype=np.float64)
    if (m.shape != (4,4) or not np.isfinite(m).all() or not np.allclose(m[3], [0,0,0,1])
            or abs(np.linalg.det(m[:3,:3])) < 1e-15):
        raise ValueError('Expected a finite nonsingular affine transform')
    return m


class Asset:
    def __init__(self, folder):
        root = Path(folder)
        doc = json.loads((root/'asset.json').read_bytes())
        if doc['version'] != 1 or doc['axes'] != 'Z-up RH metres':
            raise ValueError('Unsupported asset')
        self.nodes = doc['nodes']
        self.materials = doc['materials']
        self.blocks = {}
        with (root/'vertices.bin').open('rb') as f:
            for digest, spec in doc['blocks'].items():
                n, stride = spec['shape']
                if spec['offset'] != f.tell() or stride not in (6,8) or n <= 0 or n % 3:
                    raise ValueError('Invalid vertex layout')
                data = f.read(n*stride*4)
                if len(data) != n*stride*4 or sha256(data).hexdigest() != digest:
                    raise ValueError('Corrupt mesh block')
                self.blocks[digest] = np.frombuffer(data, dtype='<f4').reshape(n, stride)
            if f.read(1):
                raise ValueError('Trailing geometry data')
        self.rest = {key:matrix(node['local']) for key,node in self.nodes.items()}
        seen, active, self.order = set(), set(), []
        def visit(k):
            if k in active:
                raise ValueError('Cyclic parent')
            if k in seen:
                return
            active.add(k)
            node = self.nodes[k]
            if node['parent'] is not None:
                visit(node['parent'])
            for digest, mid in node['parts']:
                if digest not in self.blocks or mid not in self.materials:
                    raise ValueError('Unresolved part')
            active.remove(k)
            seen.add(k)
            self.order.append(k)
        for k in self.nodes:
            visit(k)

    def find(self, name):
        keys = [k for k,n in self.nodes.items() if n['name'] == name]
        if len(keys) != 1:
            raise KeyError(f'Expected one {name!r}; found {len(keys)}. Use a qualified ID.')
        return keys[0]

    def world(self, pose=None, root=None):
        """Compose without advancing any clock. Overrides replace local matrices by part ID."""
        pose = {} if pose is None else pose
        if pose.keys() - self.nodes.keys():
            raise KeyError('Unresolved pose IDs')
        origin = np.eye(4) if root is None else matrix(root)
        result = {}
        for k in self.order:
            parent = self.nodes[k]['parent']
            local = matrix(pose[k]) if k in pose else self.rest[k]
            result[k] = (origin if parent is None else result[parent]) @ local
        return result


class Clip:
    def __init__(self, path, asset):
        doc = json.loads(Path(path).read_bytes())
        self.first, self.last, self.fps = doc['first'], doc['last'], doc['fps']
        if doc['version'] != 1 or self.last < self.first or not 0 < self.fps < float('inf'):
            raise ValueError('Invalid clip')
        if doc['tracks'].keys() - asset.nodes.keys():
            raise KeyError('Missing animated part; rebind explicitly')
        self.tracks = {}
        for k, frames in doc['tracks'].items():
            if len(frames) != self.last-self.first+1:
                raise ValueError('Wrong track length')
            self.tracks[k] = np.stack([matrix(frame) for frame in frames])

    def at(self, frame):
        if type(frame) is not int or not self.first <= frame <= self.last:
            raise ValueError('Choose a recorded integer frame')
        return {k: track[frame-self.first].copy() for k,track in self.tracks.items()}
