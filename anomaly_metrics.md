# Step 5: anomaly detection: results

Detectors are trained on normal windows only; alarm threshold = 99% quantile of held-out normal scores (target false-alarm rate 1%). 56 features (capture-specific columns excluded).

Reference, step-4 rule baseline (hold-out): precision 0.9377, recall 0.9996, F1 0.9677, false-alarm rate 0.0953.

## Protocol A: train and calibrate on the single attack-free recording

| model | ROC-AUC | PR-AUC | precision | recall | F1 | false-alarm rate | recall @1% FAR | ms / window |
|---|---|---|---|---|---|---|---|---|
| iforest | 0.9859 | 0.9894 | 0.9446 | 0.9313 | 0.9379 | 0.0784 | 0.7181 | 0.0079 |
| ocsvm | 0.9913 | 0.9881 | 0.9453 | 0.9992 | 0.9715 | 0.0830 | 0.0000 | 0.0095 |
| pca | 0.9989 | 0.9992 | 0.9419 | 0.9994 | 0.9698 | 0.0885 | 0.9907 | 0.0009 |
| autoencoder | 0.9983 | 0.9987 | 0.9465 | 0.9993 | 0.9722 | 0.0811 | 0.9852 | 0.0010 |

## Protocol B: leave-one-recording-out (calibrated on other sessions, tested on an unseen one)

| model | ROC-AUC | PR-AUC | precision | recall | F1 | false-alarm rate | recall @1% FAR | ms / window |
|---|---|---|---|---|---|---|---|---|
| iforest | 0.9928 | 0.9934 | 0.9890 | 0.7248 | 0.8365 | 0.0116 | 0.8087 | 0.0090 |
| ocsvm | 0.9996 | 0.9997 | 0.9901 | 0.9961 | 0.9931 | 0.0143 | 0.9972 | 0.0162 |
| pca | 0.9999 | 0.9999 | 0.9857 | 0.9980 | 0.9918 | 0.0208 | 0.9986 | 0.0006 |
| autoencoder | 0.9998 | 0.9999 | 0.9853 | 0.9974 | 0.9913 | 0.0213 | 0.9972 | 0.0010 |

Best model (Protocol B mean PR-AUC): **pca**

## Detail: pca, protocol A

| class | windows | recall at alarm threshold | AUC vs normal |
|---|---|---|---|
| DOS_FLOODING | 14056 | 1.0000 | 1.0000 |
| FUZZING_INJECTION | 15822 | 1.0000 | 1.0000 |
| RPM_SPOOFING | 10703 | 0.9982 | 0.9956 |
| GEAR_SPOOFING | 10663 | 0.9989 | 0.9993 |

| injected share | windows | recall |
|---|---|---|
| 0.00-0.05 | 328 | 0.9055 |
| 0.05-0.20 | 960 | 1.0000 |
| 0.20-0.50 | 36728 | 1.0000 |
| 0.50-1.00 | 13228 | 1.0000 |

False-alarm rate on normal windows by distance (in windows) to the nearest attack window:

| distance | windows | false-alarm rate |
|---|---|---|
| 1 | 2400 | 0.2254 |
| 2-5 | 9600 | 0.1081 |
| 6-30 | 22930 | 0.0652 |
| >30 | 765 | 0.1137 |

False alarms by file: {'dos': 1166, 'fuzzy': 1194, 'rpm': 368, 'gear': 432}; false-alarm rate on normal windows containing ID 0x2b0: 0.13910119229593396

## Detail: pca, protocol B

| class | windows | recall at alarm threshold | AUC vs normal |
|---|---|---|---|
| DOS_FLOODING | 14056 | 1.0000 | 1.0000 |
| FUZZING_INJECTION | 15822 | 1.0000 | 1.0000 |
| RPM_SPOOFING | 10703 | 0.9964 | 0.9999 |
| GEAR_SPOOFING | 10663 | 0.9939 | 0.9997 |

| injected share | windows | recall |
|---|---|---|
| 0.00-0.05 | 328 | 0.6890 |
| 0.05-0.20 | 960 | 0.9979 |
| 0.20-0.50 | 36728 | 1.0000 |
| 0.50-1.00 | 13228 | 1.0000 |

False-alarm rate on normal windows by distance (in windows) to the nearest attack window:

| distance | windows | false-alarm rate |
|---|---|---|
| 1 | 2400 | 0.0558 |
| 2-5 | 9600 | 0.0293 |
| 6-30 | 22930 | 0.0137 |
| >30 | 765 | 0.0183 |

False alarms by file: {'dos': 223, 'fuzzy': 463, 'rpm': 21, 'gear': 36}; false-alarm rate on normal windows containing ID 0x2b0: 0.07642922653622745