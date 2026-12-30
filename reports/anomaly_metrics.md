# Step 5: anomaly detection: results

Detectors are trained on normal windows only; alarm threshold = 99% quantile of held-out normal scores (target false-alarm rate 1%). 56 features (capture-specific columns excluded).

Reference, step-4 rule baseline (hold-out): precision 0.9974, recall 0.9996, F1 0.9985, false-alarm rate 0.0038.

## Protocol A: train and calibrate on the single attack-free recording

| model | ROC-AUC | PR-AUC | precision | recall | F1 | false-alarm rate | recall @1% FAR | ms / window |
|---|---|---|---|---|---|---|---|---|
| iforest | 0.9862 | 0.9895 | 0.9451 | 0.9311 | 0.9381 | 0.0776 | 0.7150 | 0.0053 |
| ocsvm | 0.9913 | 0.9882 | 0.9457 | 0.9992 | 0.9717 | 0.0824 | 0.0000 | 0.0059 |
| pca | 0.9990 | 0.9992 | 0.9445 | 0.9994 | 0.9712 | 0.0843 | 0.9908 | 0.0008 |
| autoencoder | 0.9984 | 0.9988 | 0.9469 | 0.9993 | 0.9724 | 0.0805 | 0.9853 | 0.0009 |

## Protocol B: leave-one-recording-out (calibrated on other sessions, tested on an unseen one)

| model | ROC-AUC | PR-AUC | precision | recall | F1 | false-alarm rate | recall @1% FAR | ms / window |
|---|---|---|---|---|---|---|---|---|
| iforest | 0.9927 | 0.9931 | 0.9870 | 0.7320 | 0.8406 | 0.0139 | 0.7907 | 0.0059 |
| ocsvm | 0.9996 | 0.9997 | 0.9893 | 0.9961 | 0.9927 | 0.0155 | 0.9971 | 0.0092 |
| pca | 0.9999 | 0.9999 | 0.9895 | 0.9979 | 0.9936 | 0.0153 | 0.9983 | 0.0004 |
| autoencoder | 0.9999 | 0.9999 | 0.9867 | 0.9977 | 0.9922 | 0.0193 | 0.9977 | 0.0006 |

Best model (Protocol B mean PR-AUC): **pca**

## Detail: pca, protocol A

| class | windows | recall at alarm threshold | AUC vs normal |
|---|---|---|---|
| DOS_FLOODING | 14056 | 1.0000 | 1.0000 |
| FUZZING_INJECTION | 15822 | 1.0000 | 1.0000 |
| RPM_SPOOFING | 10703 | 0.9982 | 0.9957 |
| GEAR_SPOOFING | 10663 | 0.9989 | 0.9993 |

| injected share | windows | recall |
|---|---|---|
| 0.00-0.05 | 327 | 0.9052 |
| 0.05-0.20 | 952 | 1.0000 |
| 0.20-0.50 | 36672 | 1.0000 |
| 0.50-1.00 | 13293 | 1.0000 |

False-alarm rate on normal windows by distance (in windows) to the nearest attack window:

| distance | windows | false-alarm rate |
|---|---|---|
| 1 | 2400 | 0.2204 |
| 2-5 | 9600 | 0.1042 |
| 6-30 | 22930 | 0.0607 |
| >30 | 765 | 0.1137 |

False alarms by file: {'dos': 1166, 'fuzzy': 1042, 'rpm': 368, 'gear': 432}

## Detail: pca, protocol B

| class | windows | recall at alarm threshold | AUC vs normal |
|---|---|---|---|
| DOS_FLOODING | 14056 | 1.0000 | 1.0000 |
| FUZZING_INJECTION | 15822 | 1.0000 | 1.0000 |
| RPM_SPOOFING | 10703 | 0.9963 | 0.9996 |
| GEAR_SPOOFING | 10663 | 0.9934 | 0.9998 |

| injected share | windows | recall |
|---|---|---|
| 0.00-0.05 | 327 | 0.6697 |
| 0.05-0.20 | 952 | 0.9979 |
| 0.20-0.50 | 36672 | 1.0000 |
| 0.50-1.00 | 13293 | 1.0000 |

False-alarm rate on normal windows by distance (in windows) to the nearest attack window:

| distance | windows | false-alarm rate |
|---|---|---|
| 1 | 2400 | 0.0550 |
| 2-5 | 9600 | 0.0244 |
| 6-30 | 22930 | 0.0070 |
| >30 | 765 | 0.0248 |

False alarms by file: {'dos': 232, 'fuzzy': 233, 'rpm': 34, 'gear': 46}

