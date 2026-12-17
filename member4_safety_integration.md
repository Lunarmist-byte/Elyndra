# Member 4 - Safety, Generalization and System Integration

**Project:** Elyndra - AI-Assisted ECU Diagnostic and Calibration System  
**Member:** 4 - Safety, Generalization and System Integration  
**Status:** Documentation and interface specifications ready for implementation

## Member 4 Objective

Ensure the system is robust across supported conditions, prevent unsafe calibration actions, and integrate the modules into a complete demonstrator.

## Member 4 Tasks

| # | Task | Status |
|---|------|--------|
| 1 | Define system-level requirements and interfaces with all team members | Done (this doc) |
| 2 | Establish dataset splitting rules to prevent data leakage | Done (this doc) |
| 3 | Evaluate model performance on excluded vehicles/trips/conditions | Planned |
| 4 | Assess cross-vehicle generalization and domain differences | Planned |
| 5 | Investigate out-of-distribution detection for unfamiliar conditions | Planned |
| 6 | Coordinate model benchmarking with Member 2 | Planned |
| 7 | Define hard safety constraints for each calibration use case with Member 3 | Done (this doc) |
| 8 | Implement deterministic checks to reject unsafe/incompatible proposals | Done (interface spec) |
| 9 | Implement authorization and approval requirements | Done (interface spec) |
| 10 | Define safe handling of communication loss and interrupted updates | Done (this doc) |
| 11 | Coordinate rollback and recovery validation | Done (interface spec) |
| 12 | Implement post-calibration monitoring requirements | Done (this doc) |
| 13 | Integrate acquisition, diagnosis, calibration, safety modules | Planned |
| 14 | Coordinate dashboard and end-to-end testing | Planned |
| 15 | Produce final system validation and performance report | Planned |

## Member 4 Deliverables

| Deliverable | File(s) | Status |
|-------------|---------|--------|
| Dataset and generalization evaluation plan | `member4/generalization_plan.md` | Done |
| Cross-vehicle or cross-condition test report | `member4/test_report.md` | Template |
| Safety requirements and constraint checks | `member4/safety_requirements.md` | Done |
| Authorization and audit mechanism | `member4/authorization.md` | Done |
| Failure handling and recovery test report | `member4/recovery_report.md` | Template |
| Integrated system and dashboard | `member4/dashboard.md` | Interface spec |
| End-to-end demonstration and final validation report | `member4/validation_report.md` | Template |

## Member 4 → Member 3 Interface (Safety Constraints)

Member 4 defines the hard safety constraints that Member 3's calibration proposals must pass. These constraints are ECU-agnostic and loaded from ECU-specific configuration.

### Safety Constraint Categories

| Category | Description | Enforcement |
|----------|-------------|-------------|
| **Bounds** | Parameter min/max from A2L | Deterministic check before write |
| **Rate-of-change** | max_delta per step | Deterministic check before write |
| **ASIL class** | Safety integrity level per parameter | Deterministic authorization check |
| **Authorization** | Member 4 approval required | Deterministic gate before write |
| **Readback verification** | Post-write read must match | Deterministic verification after write |
| **Post-calibration monitoring** | Monitor after apply | Runtime check |

### Safety Constraint Configuration (ECU-Agnostic)

Member 4 loads constraints from ECU-specific JSON configuration:

```json
{
  "ecu_id": "bench-ecu-01",
  "safety_constraints": {
    "max_concurrent_changes": 3,
    "max_total_delta_percent": 20,
    "required_authorization_level": "ASIL_C",
    "post_calibration_monitoring_seconds": 300,
    "rollback_on_monitoring_failure": true,
    "communication_loss_action": "hold_last_known_good"
  },
  "parameter_constraints": {
    "fuel_injector_scaling": {
      "min": 0.85,
      "max": 1.15,
      "max_delta": 0.05,
      "asil": "ASIL_C",
      "requires_authorization": true,
      "readback_required": true
    }
  },
  "fault_constraints": {
    "lean_condition": {
      "max_candidates": 3,
      "require_post_monitoring": true,
      "rollback_on_failure": true
    }
  }
}
```

## Member 4 → Member 2 Interface (Model Benchmarking)

Member 4 coordinates model benchmarking with Member 2 and evaluates generalization.

### Dataset Splitting Rules (Prevent Data Leakage)

| Split | Rule | Purpose |
|-------|------|---------|
| **Train** | 60% of trips, randomly selected | Model training |
| **Validation** | 20% of trips, held out from train | Hyperparameter tuning |
| **Test** | 20% of trips, complete trips held out | Final evaluation |
| **Cross-vehicle** | Complete vehicles excluded from train | Generalization assessment |
| **Cross-condition** | Complete operating conditions excluded | Domain robustness |

**Data leakage prevention:**
- No signal from the same trip appears in both train and test
- No signal from the same vehicle appears in both train and cross-vehicle test
- No signal from the same operating condition (cold start, highway, idle) appears in both train and cross-condition test
- Temporal splitting: training data must precede test data chronologically

### Model Evaluation Metrics

| Metric | Threshold | Purpose |
|--------|-----------|---------|
| Accuracy | ≥ 90% | Overall fault detection |
| Precision | ≥ 85% | False positive control |
| Recall | ≥ 90% | False negative control |
| F1-score | ≥ 87% | Balanced performance |
| Confidence calibration | Brier score ≤ 0.1 | Uncertainty reliability |
| OOD detection AUC | ≥ 0.85 | Unfamiliar condition detection |

### Out-of-Distribution (OOD) Detection

| Method | Threshold | Action |
|--------|-----------|--------|
| Mahalanobis distance | > 3σ | Flag as OOD |
| Prediction entropy | > 0.7 | Abstain from diagnosis |
| Maximum softmax probability | < 0.6 | Flag as uncertain |
| Reconstruction error (AE) | > 2σ | Flag as OOD |

## Member 4 Authorization and Audit Mechanism

### Authorization Levels

| Level | Description | Required For |
|-------|-------------|--------------|
| **LEVEL_0** | Read-only | Observation, diagnostics |
| **LEVEL_1** | Approve read-only changes | Non-safety parameter monitoring |
| **LEVEL_2** | Approve calibration changes | ASIL_A, ASIL_B parameters |
| **LEVEL_3** | Approve safety-critical changes | ASIL_C, ASIL_D parameters |
| **LEVEL_4** | Emergency override | Recovery, rollback only |

### Authorization Workflow

```
Member 3 proposes calibration → Member 4 safety gate checks constraints →
Member 4 authorizer (LEVEL_2/3/4) approves/rejects → Member 3 applies →
Member 4 post-calibration monitoring → Member 4 verification
```

### Audit Log Format

| Field | Description |
|-------|-------------|
| `timestamp` | ISO 8601 UTC |
| `ecu_id` | Target ECU identifier |
| `fault_category` | Diagnosed fault |
| `parameter` | Calibration parameter |
| `old_value` | Pre-change value |
| `new_value` | Post-change value |
| `authorized_by` | Member 4 authorizer ID |
| `authorization_level` | LEVEL_0..4 |
| `safety_checks_passed` | Boolean array |
| `readback_verified` | Boolean |
| `rollback_performed` | Boolean |
| `post_calibration_status` | PASS/FAIL/PENDING |

## Member 4 Failure Handling and Recovery

### Communication Loss Handling

| Scenario | Detection | Action | Recovery |
|----------|-----------|--------|----------|
| CAN bus loss | No frames for > 500ms | Hold last known good values | Reconnect + re-verify |
| XCP connection loss | No response for > 1000ms | Abort pending writes | Reconnect + re-baseline |
| ECU reset during calibration | Unexpected disconnect | Mark package as interrupted | Rollback on reconnect |
| Write timeout | No ACK within timeout | Abort write | Retry up to 3×, then rollback |

### Interrupted Update Recovery

| State | Recovery Action |
|-------|-----------------|
| Proposed (not applied) | Discard package |
| Approved (not applied) | Re-approve or discard |
| Applied (write in progress) | Rollback to baseline on next connect |
| Applied (write complete) | Post-calibration monitoring |
| Rolled back | Re-apply from last known good |

## Member 4 → Member 3 Integration Interface

### Deterministic Safety Check Function

Member 4 provides a deterministic check function that Member 3 calls before any write:

```
safety_check(package, ecu_config) -> (passed: bool, violations: list[str])
```

Checks performed:
1. All parameter values within `[min, max]`
2. All deltas within `max_delta`
3. ASIL class authorization level sufficient
4. Authorization granted by Member 4
5. No conflicting parameters (same parameter, multiple changes)
6. Baseline snapshot exists
7. Rollback target defined

### Post-Calibration Monitoring Interface

```
monitor_post_calibration(package, duration_seconds) -> (passed: bool, violations: list[str])
```

Monitors:
- All changed parameters remain within bounds
- No new DTCs appear
- No fault re-occurrence
- Signal stability (no oscillations)

## Module Interfaces Summary

### Member 1 → Member 4 (Data Interface)

| Data | Description |
|------|-------------|
| Timestamped decoded signals | For timing analysis |
| Signal quality indicators | Missing, delayed, duplicated, invalid |
| Vehicle/ECU metadata | ECU ID, VIN, calibration version |
| Throughput, packet loss, latency | For real-time verification |

### Member 2 → Member 4 (Model Benchmarking)

| Data | Description |
|------|-------------|
| Model predictions + confidence | For generalization evaluation |
| Training/validation/test splits | For data leakage verification |
| OOD detection scores | For unfamiliar condition handling |
| Benchmark metrics | For cross-model comparison |

### Member 3 → Member 4 (Calibration Safety)

| Data | Description |
|------|-------------|
| Candidate calibration package | For safety constraint checking |
| ECU compatibility info | For constraint matching |
| Intended effect | For post-calibration monitoring |
| Validation evidence | For authorization decision |

### Member 4 → Member 3 (Authorization/Safety)

| Data | Description |
|------|-------------|
| Authorization decision | Approve/reject with reason |
| Constraint violations | List of failed checks |
| Required recovery conditions | Rollback/monitoring requirements |

### All Modules → Integration (Health Status)

| Data | Description |
|------|-------------|
| Health status | OK/DEGRADED/FAULT |
| Logs | All module events |
| Errors | All error codes and messages |
| Version information | All module versions |
| Performance data | Latency, throughput, packet loss |

## Standards Alignment

| Standard | Application |
|----------|-------------|
| ISO 26262 | Functional safety, ASIL classes, safety goals |
| ISO 21434 | Cybersecurity engineering, authorization |
| ISO 14229-1 | UDS diagnostic services, security access |
| ASAM XCP | Calibration/measurement protocol |
| ASAM MCD-2 MC / A2L | Calibration description format |

## Next Steps for Member 4 Implementation

1. Implement `safety_check()` deterministic function
2. Implement authorization service (LEVEL_0..4)
3. Implement audit logging (JSON append-only)
4. Implement post-calibration monitoring
5. Implement rollback validation
6. Integrate with Member 1/2/3 modules
7. Build dashboard for end-to-end testing
8. Produce final validation report
