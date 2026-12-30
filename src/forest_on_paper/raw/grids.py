"""Grid value to region value: the area-weighted mean of Equation 1."""

import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely import STRtree
from shapely.geometry import box

FINE = 0.05  # degrees; step of the helper grid used by paint_mean
LAT = np.arange(71.975, 27, -FINE)
LON = np.arange(-31.975, 45.95, FINE)


def overlap_weights(geometry, lat, lon, half=0.125):
    """For every region the grid cells it touches and the area of each overlap.

    Areas are measured in square degrees and multiplied by cos(latitude).
    """
    cells = [box(x - half, y - half, x + half, y + half) for y in lat for x in lon]
    tree = STRtree(cells)
    out = []
    for shape in geometry:
        index = tree.query(shape, predicate="intersects")
        area = np.array([cells[j].intersection(shape).area for j in index])
        out.append((index, area * np.cos(np.radians(lat[index // len(lon)]))))
    return out


def overlap_mean(values, weights):
    """Weighted mean of a flat grid for every region. Empty cells are left out."""
    out = np.full(len(weights), np.nan)
    for i, (index, area) in enumerate(weights):
        known = np.isfinite(values[index])
        if known.any() and area[known].sum() > 0:
            out[i] = (values[index][known] * area[known]).sum() / area[known].sum()
    return out


class PaintedRegions:
    """Regions painted on a 0.05 degree grid, for sources with many empty sea cells."""

    def __init__(self, geometry):
        self.count = len(geometry)
        self.points = geometry.representative_point()
        corner = from_origin(LON[0] - FINE / 2, LAT[0] + FINE / 2, FINE, FINE)
        shapes = ((shape, i + 1) for i, shape in enumerate(geometry))
        size = (len(LAT), len(LON))
        self.label = rasterize(shapes, size, transform=corner, dtype="int32").ravel()
        self.weight = np.repeat(np.cos(np.radians(LAT))[:, None], len(LON), axis=1).ravel()

    def mean(self, field, method="nearest"):
        """Mean of an xarray field. Small islands without a cell take the land cells within 0.75 degrees."""
        lat = next(c for c in field.coords if c.startswith("lat"))
        lon = next(c for c in field.coords if c.startswith("lon"))
        cells = field.interp({lat: LAT, lon: LON}, method=method).values.ravel()
        use = (self.label > 0) & np.isfinite(cells)
        size = self.count + 1
        weight = np.bincount(self.label[use], self.weight[use], size)[1:]
        total = np.bincount(self.label[use], self.weight[use] * cells[use], size)[1:]
        out = np.divide(total, weight, out=np.full(self.count, np.nan), where=weight > 0)
        for i in np.flatnonzero(~np.isfinite(out)):
            point = self.points.iloc[i]
            near = (abs(field[lat] - point.y) < 0.75) & (abs(field[lon] - point.x) < 0.75)
            out[i] = float(field.where(near, drop=True).mean())
        return out
