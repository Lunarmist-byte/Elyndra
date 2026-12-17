# Independent-session evaluation (raw normal_run_data, a different drive)

C = trained and calibrated on the independent normal recording, tested on the four attack recordings. D = models trained on attack-recording normals only, false-alarm rate on the independent normal recording.

| model | C ROC-AUC | C PR-AUC | C precision | C recall | C false-alarm rate | D false-alarm rate |
|---|---|---|---|---|---|---|
| iforest | 0.9849 | 0.9884 | 0.9104 | 0.9969 | 0.1409 | 0.0002 |
| ocsvm | 0.9799 | 0.9730 | 0.8252 | 0.9998 | 0.3040 | 0.0359 |
| pca | 0.9880 | 0.9907 | 0.9216 | 0.9997 | 0.1221 | 0.2580 |
| autoencoder | 0.9925 | 0.9939 | 0.9224 | 0.9998 | 0.1207 | 0.1210 |

Rules R1-R5, profile from the independent recording (C): precision 0.9974, recall 0.9996, false-alarm rate 0.0037; false alarms by file {'dos': 26, 'fuzzy': 50, 'rpm': 34, 'gear': 23}
Rules, false-alarm rate on the independent normal recording (D): profile from attack-free tail 0.0000, profile from all attack recordings 0.0000
