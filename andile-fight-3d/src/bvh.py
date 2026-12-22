"""Minimal BVH reader + forward kinematics (CMU MotionBuilder-friendly files, Y-up)."""
import numpy as np

def _rot(axis, deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a); z = np.zeros_like(a); o = np.ones_like(a)
    m = {'X': [[o, z, z], [z, c, -s], [z, s, c]],
         'Y': [[c, z, s], [z, o, z], [-s, z, c]],
         'Z': [[c, -s, z], [s, c, z], [z, z, o]]}[axis]
    return np.moveaxis(np.array(m), -1, 0)

class BVH:
    def __init__(self, path):
        self.names, self.parent, self.offset, self.chan = [], [], [], []
        stack, cur, end = [], -1, False
        lines = open(path).read().split('\n')
        for i, l in enumerate(lines):
            t = l.split()
            if not t: continue
            if t[0] in ('ROOT', 'JOINT'):
                self.names.append(t[1]); self.parent.append(cur); self.offset.append([0, 0, 0]); self.chan.append([])
                cur = len(self.names) - 1; end = False
            elif t[0] == 'End': end = True; stack.append('E')
            elif t[0] == '{': pass
            elif t[0] == '}':
                if end: end = False
                else: cur = self.parent[cur]
            elif t[0] == 'OFFSET' and not end: self.offset[cur] = [float(x) for x in t[1:4]]
            elif t[0] == 'CHANNELS': self.chan[cur] = t[2:]
            elif t[0] == 'MOTION': break
        self.offset = np.array(self.offset)
        self.data = np.array([[float(x) for x in l.split()] for l in lines[i + 3:] if l.strip()])
        self.fps = 1 / float(lines[i + 2].split()[-1])
        self.fk()

    def fk(self):
        F, J = len(self.data), len(self.names)
        self.R = np.zeros((F, J, 3, 3)); self.P = np.zeros((F, J, 3)); k = 0
        for j in range(J):
            R = np.tile(np.eye(3), (F, 1, 1)); p = np.tile(self.offset[j], (F, 1))
            for c in self.chan[j]:
                v = self.data[:, k]; k += 1
                if c.endswith('position'): p = p.copy(); p[:, 'XYZ'.index(c[0])] = v
                else: R = R @ _rot(c[0], v)
            q = self.parent[j]
            if q < 0: self.R[:, j], self.P[:, j] = R, p
            else:
                self.R[:, j] = self.R[:, q] @ R
                self.P[:, j] = self.P[:, q] + np.einsum('fab,fb->fa', self.R[:, q], p)
