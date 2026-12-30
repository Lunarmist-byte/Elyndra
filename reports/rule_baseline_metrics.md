# Step 4: rule-based baseline: results

Window = 100 ms. Hold-out = profile from the attack-free recording only, tested on the attack recordings (segment 0).
In-sample = profile from all clean traffic (optimistic, shown for reference).

## HOLD-OUT

| rule set | precision | recall | F1 | false-alarm rate | macro-F1 (5 class) |
|---|---|---|---|---|---|
| recommended (R1-R5) | 0.9974 | 0.9996 | 0.9985 | 0.0038 | 0.9988 |
| with byte-range rule R6 | 0.6559 | 1.0000 | 0.7922 | 0.7532 | 0.8784 |
| ID/count/gap only (R1-R4) | 0.9974 | 0.9996 | 0.9985 | 0.0038 | 0.9988 |
| ID/count only (R1-R3) | 0.9977 | 0.9981 | 0.9979 | 0.0032 | 0.9979 |

Windows: 86939 (51244 attack, 35695 normal)

### HOLD-OUT / recommended (R1-R5)

| class | windows | detected | correct class |
|---|---|---|---|
| DOS_FLOODING | 14056 | 1.0000 | 0.9971 |
| FUZZING_INJECTION | 15822 | 1.0000 | 1.0000 |
| RPM_SPOOFING | 10703 | 0.9993 | 0.9993 |
| GEAR_SPOOFING | 10663 | 0.9989 | 0.9989 |

Recall by share of injected frames in the window:

| injected share | windows | recall |
|---|---|---|
| 0.00-0.05 | 327 | 0.9572 |
| 0.05-0.20 | 952 | 0.9979 |
| 0.20-0.50 | 36672 | 0.9999 |
| 0.50-1.00 | 13293 | 0.9999 |

Rule fire rate (share of windows where the rule fires):

| rule | on attack windows | on normal windows |
|---|---|---|
| R1_flood | 0.2735 | 0.0000 |
| R2_unknown_id | 0.3096 | 0.0000 |
| R3_count | 0.4199 | 0.0032 |
| R4_gap | 0.4761 | 0.0006 |
| R5_dlc | 0.0045 | 0.0000 |
| R6_range | 0.0000 | 0.0000 |

False alarms by file: {'dos': 27, 'fuzzy': 50, 'rpm': 34, 'gear': 23}

### HOLD-OUT / with byte-range rule R6

| class | windows | detected | correct class |
|---|---|---|---|
| DOS_FLOODING | 14056 | 1.0000 | 0.9971 |
| FUZZING_INJECTION | 15822 | 1.0000 | 1.0000 |
| RPM_SPOOFING | 10703 | 1.0000 | 0.9993 |
| GEAR_SPOOFING | 10663 | 1.0000 | 0.9989 |

Recall by share of injected frames in the window:

| injected share | windows | recall |
|---|---|---|
| 0.00-0.05 | 327 | 1.0000 |
| 0.05-0.20 | 952 | 1.0000 |
| 0.20-0.50 | 36672 | 1.0000 |
| 0.50-1.00 | 13293 | 1.0000 |

Rule fire rate (share of windows where the rule fires):

| rule | on attack windows | on normal windows |
|---|---|---|
| R1_flood | 0.2735 | 0.0000 |
| R2_unknown_id | 0.3096 | 0.0000 |
| R3_count | 0.4199 | 0.0032 |
| R4_gap | 0.4761 | 0.0006 |
| R5_dlc | 0.0045 | 0.0000 |
| R6_range | 0.6962 | 0.7524 |

False alarms by file: {'dos': 789, 'fuzzy': 8453, 'rpm': 8815, 'gear': 8827}

## IN-SAMPLE

| rule set | precision | recall | F1 | false-alarm rate | macro-F1 (5 class) |
|---|---|---|---|---|---|
| recommended (R1-R5) | 0.9996 | 0.9996 | 0.9996 | 0.0005 | 0.9991 |
| with byte-range rule R6 | 0.9995 | 0.9998 | 0.9996 | 0.0006 | 0.9991 |
| ID/count/gap only (R1-R4) | 0.9996 | 0.9996 | 0.9996 | 0.0005 | 0.9991 |
| ID/count only (R1-R3) | 1.0000 | 0.9981 | 0.9990 | 0.0000 | 0.9983 |

Windows: 91756 (51244 attack, 40512 normal)

### IN-SAMPLE / recommended (R1-R5)

| class | windows | detected | correct class |
|---|---|---|---|
| DOS_FLOODING | 14056 | 1.0000 | 0.9971 |
| FUZZING_INJECTION | 15822 | 1.0000 | 1.0000 |
| RPM_SPOOFING | 10703 | 0.9993 | 0.9993 |
| GEAR_SPOOFING | 10663 | 0.9989 | 0.9989 |

Recall by share of injected frames in the window:

| injected share | windows | recall |
|---|---|---|
| 0.00-0.05 | 327 | 0.9572 |
| 0.05-0.20 | 952 | 0.9979 |
| 0.20-0.50 | 36672 | 0.9999 |
| 0.50-1.00 | 13293 | 0.9999 |

Rule fire rate (share of windows where the rule fires):

| rule | on attack windows | on normal windows |
|---|---|---|
| R1_flood | 0.2735 | 0.0000 |
| R2_unknown_id | 0.3096 | 0.0000 |
| R3_count | 0.4184 | 0.0000 |
| R4_gap | 0.4753 | 0.0005 |
| R5_dlc | 0.0045 | 0.0000 |
| R6_range | 0.0000 | 0.0000 |

False alarms by file: {'dos': 8, 'fuzzy': 7, 'rpm': 4, 'gear': 3}

### IN-SAMPLE / with byte-range rule R6

| class | windows | detected | correct class |
|---|---|---|---|
| DOS_FLOODING | 14056 | 1.0000 | 0.9971 |
| FUZZING_INJECTION | 15822 | 1.0000 | 1.0000 |
| RPM_SPOOFING | 10703 | 1.0000 | 0.9993 |
| GEAR_SPOOFING | 10663 | 0.9989 | 0.9989 |

Recall by share of injected frames in the window:

| injected share | windows | recall |
|---|---|---|
| 0.00-0.05 | 327 | 0.9817 |
| 0.05-0.20 | 952 | 0.9979 |
| 0.20-0.50 | 36672 | 0.9999 |
| 0.50-1.00 | 13293 | 0.9999 |

Rule fire rate (share of windows where the rule fires):

| rule | on attack windows | on normal windows |
|---|---|---|
| R1_flood | 0.2735 | 0.0000 |
| R2_unknown_id | 0.3096 | 0.0000 |
| R3_count | 0.4184 | 0.0000 |
| R4_gap | 0.4753 | 0.0005 |
| R5_dlc | 0.0045 | 0.0000 |
| R6_range | 0.3285 | 0.0002 |

False alarms by file: {'dos': 10, 'fuzzy': 8, 'rpm': 4, 'gear': 3}

