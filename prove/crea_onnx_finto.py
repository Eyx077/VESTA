#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Costruisce un ONNX con la STESSA firma di un export YOLO11 di ultralytics:
    ingresso  'images'  float32 (1,3,L,L)
    uscita    'output0' float32 (1, 4+nc, N)   cx,cy,w,h in pixel dell'input
Serve a provare tutta la catena ONNX senza scaricare i pesi veri.
"""
import numpy as np, onnx
from onnx import helper, TensorProto


def crea(percorso: str, lato: int = 1024, ancore: int = 21504,
         box=(512.0, 512.0, 100.0, 200.0), conf: float = 0.83, nc: int = 1):
    uscita = np.zeros((1, 4 + nc, ancore), dtype=np.float32)
    uscita[0, 0, 7] = box[0]; uscita[0, 1, 7] = box[1]
    uscita[0, 2, 7] = box[2]; uscita[0, 3, 7] = box[3]
    uscita[0, 4, 7] = conf
    # un secondo candidato quasi identico: verifica che la NMS lo fonda
    uscita[0, 0, 8] = box[0] + 4; uscita[0, 1, 8] = box[1] + 4
    uscita[0, 2, 8] = box[2]; uscita[0, 3, 8] = box[3]
    uscita[0, 4, 8] = conf - 0.10
    # rumore sotto soglia: non deve passare
    uscita[0, 4, 100:200] = 0.05

    costante = helper.make_node(
        "Constant", [], ["output0"],
        value=helper.make_tensor("v", TensorProto.FLOAT, uscita.shape, uscita.flatten().tolist()),
    )
    grafo = helper.make_graph(
        [costante], "yolo_finto",
        [helper.make_tensor_value_info("images", TensorProto.FLOAT, [1, 3, lato, lato])],
        [helper.make_tensor_value_info("output0", TensorProto.FLOAT, [1, 4 + nc, ancore])],
    )
    modello = helper.make_model(grafo, opset_imports=[helper.make_opsetid("", 13)])
    modello.ir_version = 9
    voce = modello.metadata_props.add(); voce.key = "names"; voce.value = "{0: 'smoke'}"
    onnx.checker.check_model(modello)
    onnx.save(modello, percorso)
    return percorso


if __name__ == "__main__":
    import sys
    print(crea(sys.argv[1] if len(sys.argv) > 1 else "yolo_finto.onnx"))
