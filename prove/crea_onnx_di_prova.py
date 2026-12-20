# SPDX-FileCopyrightText: 2026 Tommaso Pieri
# SPDX-License-Identifier: AGPL-3.0-only
# Termini aggiuntivi AGPL sez. 7: ECCEZIONE_AGPL.md
import numpy as np, onnx
from onnx import helper, TensorProto


def crea(percorso: str, lato: int = 1024, ancore: int = 21504,
         bbox=(512.0, 512.0, 100.0, 200.0), confidenza: float = 0.83, numero_classi: int = 1):
    uscita = np.zeros((1, 4 + numero_classi, ancore), dtype=np.float32)
    uscita[0, 0, 7] = bbox[0]; uscita[0, 1, 7] = bbox[1]
    uscita[0, 2, 7] = bbox[2]; uscita[0, 3, 7] = bbox[3]
    uscita[0, 4, 7] = confidenza
    uscita[0, 0, 8] = bbox[0] + 4; uscita[0, 1, 8] = bbox[1] + 4
    uscita[0, 2, 8] = bbox[2]; uscita[0, 3, 8] = bbox[3]
    uscita[0, 4, 8] = confidenza - 0.10
    uscita[0, 4, 100:200] = 0.05

    costante = helper.make_node(
        "Constant", [], ["output0"],
        value=helper.make_tensor("v", TensorProto.FLOAT, uscita.shape, uscita.flatten().tolist()),
    )
    grafo = helper.make_graph(
        [costante], "yolo_di_prova",
        [helper.make_tensor_value_info("images", TensorProto.FLOAT, [1, 3, lato, lato])],
        [helper.make_tensor_value_info("output0", TensorProto.FLOAT, [1, 4 + numero_classi, ancore])],
    )
    modello = helper.make_model(grafo, opset_imports=[helper.make_opsetid("", 13)])
    modello.ir_version = 9
    voce = modello.metadata_props.add(); voce.key = "names"; voce.value = "{0: 'smoke'}"
    onnx.checker.check_model(modello)
    onnx.save(modello, percorso)
    return percorso


if __name__ == "__main__":
    import sys
    print(crea(sys.argv[1] if len(sys.argv) > 1 else "yolo_di_prova.onnx"))
