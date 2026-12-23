# Componenti e materiali di terzi

VESTA è distribuita sotto AGPL-3.0-only (`LICENSE`). I componenti qui sotto
restano dei rispettivi autori e sotto le loro licenze. Nel programma installato i
testi completi stanno nella cartella `licenze`.

## Modello e dati

| materiale | uso | licenza | AGPL-3.0 | nel pacchetto |
|---|---|---|---|---|
| Pesi `pyronear/yolo11s_rapid-raccoon_v8.1.0` ([scheda](https://huggingface.co/pyronear/yolo11s_rapid-raccoon_v8.1.0)) | rilevamento del fumo | AGPL-3.0 | compatibile | sì |
| Dataset [`pyronear/pyro-sdis`](https://huggingface.co/datasets/pyronear/pyro-sdis) | addestramento dei pesi, fatto da Pyronear | Apache-2.0 | compatibile | no |
| Sequenze FIgLib di [HPWREN / UC San Diego](https://www.hpwren.ucsd.edu/) | misure; un fotogramma nella schermata del README | [CC BY-NC 4.0](https://www.hpwren.ucsd.edu/cc.html) | solo immagine di documentazione, fuori dal codice AGPL | no |
| Telecamera pubblica [FireWeb](https://fireweb.cvt-aib.org/) | prova dal vivo: nessuna immagine nel repository | del gestore | non ridistribuita | no |

Icone, logo e immagini in `docs/schermate` sono materiali del progetto, tranne
l'immagine della telecamera dentro `docs/schermate/sorveglianza.png`: Data
courtesy of HPWREN, University of California San Diego
(<https://www.hpwren.ucsd.edu/>), CC BY-NC 4.0. Sequenza
`20190610_FIRE_bh-w-mobo-c` della raccolta FIgLib: Dewangan, A., et al. (2022),
FIgLib & SmokeyNet, Remote Sensing 14(4), 1007. "HPWREN data are not intended to
be used as a decision-making tool, or as a replacement for such tools."

## Librerie nel programma installato

| componente | versione | licenza | AGPL-3.0 |
|---|---|---|---|
| Python | 3.12 | PSF-2.0 | compatibile |
| PySide6, shiboken6, Qt | 6.11.3 | LGPL-3.0-only | compatibile |
| NumPy | 2.5.5 | BSD-3-Clause e altre permissive | compatibile |
| OpenCV (headless) | 5.1.0.95 | Apache-2.0 | compatibile |
| - FFmpeg, dentro OpenCV | | LGPL-2.1-or-later | compatibile |
| - Intel IPP ICV, dentro OpenCV | 2021.10 | Intel Simplified Software License | **solo con `ECCEZIONE_AGPL.md`** |
| ONNX Runtime | 1.32.0 | MIT | compatibile |
| FlatBuffers | 25.12.19 | Apache-2.0 | compatibile |
| protobuf | 7.36.2 | BSD-3-Clause | compatibile |
| packaging | 26.4 | Apache-2.0 o BSD-2-Clause | compatibile |
| requests | 2.34.2 | Apache-2.0 | compatibile |
| urllib3, charset-normalizer | 2.8.0, 3.5.3 | MIT | compatibile |
| idna | 3.21 | BSD-3-Clause | compatibile |
| certifi | 2026.11.20 | MPL-2.0 | compatibile |
| PyYAML | 6.0.4 | MIT | compatibile |
| Mesa (`opengl32sw.dll`, con Qt) | | MIT | compatibile |
| Runtime Microsoft Visual C++ | | termini Microsoft, ridistribuibile | con `ECCEZIONE_AGPL.md` |
| PyInstaller (avvio del programma) | 6.22.3 | GPL-2.0-or-later con eccezione per il bootloader | compatibile |

Le librerie Qt restano file separati: si possono sostituire con un'altra versione.

## Solo per compilare o sviluppare

altgraph (MIT), anyio (MIT), click (BSD-3-Clause), colorama (BSD), filelock
(MIT), fsspec (BSD-3-Clause), h11 (MIT), hf-xet (Apache-2.0), httpcore2 e httpx2
(BSD-3-Clause), huggingface-hub (Apache-2.0), ml-dtypes (Apache-2.0), onnx
(Apache-2.0), pefile (MIT), pyinstaller-hooks-contrib (GPL-2.0 e Apache-2.0),
pywin32-ctypes (BSD-3-Clause), setuptools (MIT), tqdm (MPL-2.0 e MIT),
truststore (MIT), typing-extensions (PSF-2.0).

Licenze verificate alla fonte il 14/12/2026: le librerie su PyPI, pesi e dataset
sulle schede di Hugging Face.
