"""Sabit hızlı 2D Kalman filtresi ve kutu dönüşüm yardımcıları."""
from __future__ import annotations
from typing import List, Optional, Sequence
import numpy as np
_F_MAT = np.array([
    [1, 0, 0, 0, 1, 0],
    [0, 1, 0, 0, 0, 1],
    [0, 0, 1, 0, 0, 0],
    [0, 0, 0, 1, 0, 0],
    [0, 0, 0, 0, 1, 0],
    [0, 0, 0, 0, 0, 1],
], dtype=float)
_H_MAT = np.array([
    [1, 0, 0, 0, 0, 0],
    [0, 1, 0, 0, 0, 0],
    [0, 0, 1, 0, 0, 0],
    [0, 0, 0, 1, 0, 0],
], dtype=float)
_Q_MAT = np.diag([1.0, 1.0, 1.0, 1.0, 4.0, 4.0])
_R_MAT = np.diag([4.0, 4.0, 9.0, 9.0])
_I6 = np.eye(6)
def xyxy_to_cxcywh(box: Sequence[float]) -> np.ndarray:
    """[x1, y1, x2, y2] kutusunu [cx, cy, w, h] vektörüne çevirir."""
    x1, y1, x2, y2 = box
    w = max(1.0, float(x2) - float(x1))
    h = max(1.0, float(y2) - float(y1))
    return np.array([float(x1) + w / 2.0, float(y1) + h / 2.0, w, h], dtype=float)
def cxcywh_to_xyxy(
    state: Sequence[float],
    img_w: Optional[int] = None,
    img_h: Optional[int] = None,
    min_size: float = 0.0,
) -> List[float]:
    """[cx, cy, w, h, ...] durum vektörünü [x1, y1, x2, y2] kutusuna çevirir."""
    cx, cy, w, h = float(state[0]), float(state[1]), float(state[2]), float(state[3])
    if min_size > 0.0:
        w = max(min_size, w)
        h = max(min_size, h)
    x1, y1, x2, y2 = cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0
    if img_w is not None and img_h is not None:
        fw, fh = float(img_w), float(img_h)
        x1 = max(0.0, min(fw, x1))
        y1 = max(0.0, min(fh, y1))
        x2 = max(0.0, min(fw, x2))
        y2 = max(0.0, min(fh, y2))
    return [x1, y1, x2, y2]
class Kalman2DFiltre:
    """Tek bir nesne için sabit hızlı 2D Kalman durum tahmincisi."""
    def __init__(self, init_box: Sequence[float]):
        cx, cy, w, h = xyxy_to_cxcywh(init_box)
        self.x = np.array([cx, cy, w, h, 0.0, 0.0], dtype=float)
        self.P = np.diag([10.0, 10.0, 10.0, 10.0, 100.0, 100.0])
    def predict(self, min_size: float = 0.0) -> np.ndarray:
        self.x = _F_MAT @ self.x
        self.P = _F_MAT @ self.P @ _F_MAT.T + _Q_MAT
        if min_size > 0.0:
            self.x[2] = max(min_size, self.x[2])
            self.x[3] = max(min_size, self.x[3])
        return self.x
    def update(self, box: Sequence[float]) -> np.ndarray:
        z = xyxy_to_cxcywh(box)
        y = z - _H_MAT @ self.x
        S = _H_MAT @ self.P @ _H_MAT.T + _R_MAT
        K = self.P @ _H_MAT.T @ np.linalg.inv(S)
        self.x = self.x + K @ y
        self.P = (_I6 - K @ _H_MAT) @ self.P
        return self.x
