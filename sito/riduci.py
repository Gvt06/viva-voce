# /// script
# requires-python = ">=3.12"
# dependencies = ["onnx==1.24.0", "numpy==2.5.5"]
# ///
"""Riduce a 8 bit i modelli della voce (da 398 a 102 MB): i pesi restano interi nel file e il browser li ricompone una volta sola, all'apertura.
Lo lancia pacchi.py con «uv run», con le versioni fissate qui sopra: a file uguali deve dare file uguali.

    uv run sito/riduci.py <cartella dei modelli originali> <cartella di uscita>
"""
import sys
from pathlib import Path

import numpy as np
import onnx
from onnx import helper, numpy_helper

SMALL = 2000  # i pesi piccoli restano com'erano: contano poco nel peso e molto nella voce


def reduce(src: Path, dst: Path) -> None:
    m = onnx.load(str(src))
    keep, undo = [], []
    for i in m.graph.initializer:
        a = numpy_helper.to_array(i)
        if a.dtype != np.float32 or a.size < SMALL:
            keep.append(i)
            continue
        rows = a.ndim > 1  # una scala per riga: con una sola la voce diventa rauca
        top = np.abs(a).max(axis=tuple(range(1, a.ndim))) if rows else np.abs(a).max()
        scale = np.where(top > 0, top / 127, 1).astype(np.float32)
        q = np.clip(np.round(a / (scale.reshape((-1,) + (1,) * (a.ndim - 1)) if rows else scale)), -127, 127).astype(np.int8)
        keep += [numpy_helper.from_array(q, i.name + "_q8"), numpy_helper.from_array(np.asarray(scale), i.name + "_s"),
                 numpy_helper.from_array(np.zeros(scale.shape, np.int8), i.name + "_z")]
        undo.append(helper.make_node("DequantizeLinear", [i.name + "_q8", i.name + "_s", i.name + "_z"], [i.name], name=i.name + "_dq", **({"axis": 0} if rows else {})))
    nodes = list(m.graph.node)
    del m.graph.initializer[:], m.graph.node[:]
    m.graph.initializer.extend(keep)
    m.graph.node.extend(undo + nodes)
    onnx.checker.check_model(m)
    onnx.save(m, str(dst))


for f in sorted(Path(sys.argv[1]).glob("*.onnx")):
    reduce(f, Path(sys.argv[2]) / f.name)
