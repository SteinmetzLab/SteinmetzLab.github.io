"""Export the compact spike raster behind the homepage title, the header ribbon on every
page, and the homepage's spike explorer (the panel with the 2 s / 8 s / 30 s buttons).

Writes ``assets/raster_b64.json``: per-neuron depths plus every spike in the window, as
base64 typed arrays (uint16 time bins, uint8 row index, so at most 255 neurons).

Source since 2026-12-02: one shank of FD_016 2026-11-13/1 -- Probe 1 (p1_imec0), shank 0,
the 240 units passing QC (`pass_rescued`) -- over the same 80 s window as the 4,325-neuron
wall and the Breaking Barriers talk movie: Timeline 1102-1182 s, picked as the least
synchronized stretch of the session (see the README in
D:\\Dropbox\\presentations\\2026-11-20_BreakingBarriers\\rasterMovie). It reads that folder's
export, D:/temp/fd016_raster/units.npz, so re-run export_fd016.py there if D:\\temp has been
cleared. Before that, this read 141 units of a 2024 workshop recording straight from a
Kilosort folder on Y:.
"""
import base64
import json
from pathlib import Path

import numpy as np

SRC = Path(r"D:/temp/fd016_raster/units.npz")
OUT = Path(__file__).resolve().parent.parent / "assets"

PROBE, SHANK = 0, 0         # 0-based indices into the export: Probe 1, shank 0
BIN_MS = 2                  # time quantization; 80 s / 2 ms = 40000 bins, fits uint16

z = np.load(SRC)
meta, row, t_ms = z["meta"], z["row"], z["t_ms"]
dur_s = float(z["window_dur_s"])
units = np.where((meta[:, 0] == PROBE) & (meta[:, 1] == SHANK))[0]
assert 0 < units.size < 256, "row index must fit in a uint8"

# meta[:, 2] is um along the shank from the bottom of the channel map, so a LARGER value sits
# closer to the brain surface. Sort descending so row 0 -- drawn at the top of a canvas -- is
# the most superficial unit and the tip end lands at the bottom, as a raster is normally read.
order = units[np.argsort(-meta[units, 2])]
depth = meta[order, 2]
row_of = np.full(len(meta), -1, np.int64)
row_of[order] = np.arange(order.size)

sel = row_of[row] >= 0
ts, rows = t_ms[sel].astype(np.float64), row_of[row[sel]]
o = np.argsort(ts, kind="stable")     # the web decoder binary-searches on time
ts, rows = ts[o], rows[o]

tb = np.clip(np.round(ts / BIN_MS), 0, 65535).astype(np.uint16)
asset = {
    "meta": {
        "source": "FD_016 2026-11-13, Probe 1 shank 0, Timeline "
                  f"{float(z['window_start_tl_s']):.0f}-{float(z['window_start_tl_s']) + dur_s:.0f} s "
                  "(Kilosort 4, units passing QC)",
        "n_neurons": int(order.size),
        "duration_s": dur_s,
        "n_spikes": int(tb.size),
        "bin_ms": BIN_MS,
        "y_from_tip_um": [float(depth.min()), float(depth.max())],
    },
    # microns from the tip end, one per row, in drawing order (top row first)
    "depth": [round(float(v), 1) for v in depth],
    "t": base64.b64encode(tb.tobytes()).decode("ascii"),
    "r": base64.b64encode(rows.astype(np.uint8).tobytes()).decode("ascii"),
}
p = OUT / "raster_b64.json"
p.write_text(json.dumps(asset, separators=(",", ":")))
print(f"wrote {p}  {p.stat().st_size / 1024:.1f} KB  ({order.size} neurons, {tb.size:,} spikes, "
      f"{dur_s:.0f} s, y {depth.min():.0f}-{depth.max():.0f} um from tip)")
