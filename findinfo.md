### Project goal

Develop an AI-assisted ECU diagnostic and calibration system that:

1.  Acquires and decodes vehicle CAN data in real time.
2.  Detects abnormal vehicle and ECU behaviour.
3.  Identifies probable faults and their root causes.
4.  Determines whether a fault is calibration-related.
5.  Recommends and validates suitable calibration changes.
6.  Demonstrates supported online calibration (hot calibration) on a
    compatible test ECU.
7.  Enforces safety, authorization, verification, and recovery
    mechanisms.

**Development principle:** Build and validate the diagnostic system
first. Develop calibration and hot-calibration capabilities separately
on a compatible bench ECU. Do not apply unvalidated AI-generated
calibration changes to a road-going vehicle.

------------------------------------------------------------------------

## 1. Team allocation

### Member 1 --- CAN Data Acquisition and Processing

**Objective:** Build the complete real-time vehicle data acquisition and
preprocessing subsystem.

Tasks:

-   [ ] Establish communication with a vehicle CAN bus or a CAN bench
    setup.
-   [ ] Capture and timestamp raw CAN frames.
-   [ ] Store and replay recorded CAN traffic.
-   [ ] Decode CAN frames using available DBC definitions.
-   [ ] Identify the vehicle parameters required by the diagnostic
    system.
-   [ ] Create a standardized data format for decoded signals.
-   [ ] Build a low-latency data processing pipeline.
-   [ ] Implement CAN ID filtering and efficient buffering.
-   [ ] Handle missing, delayed, duplicated, and invalid messages.
-   [ ] Synchronize signals and calculate basic derived features.
-   [ ] Measure data throughput, packet loss, and processing latency.
-   [ ] Provide a stable data interface for the AI and integration
    modules.

**Expected deliverables:**

-   Working CAN acquisition module.
-   Raw CAN logger and replay tool.
-   CAN decoding module.
-   Standardized vehicle-signal stream.
-   Preprocessing and feature extraction module.
-   Latency and data-quality report.

### Member 2 --- AI Diagnosis and Fault Detection (Aswin S Tushar)

**Objective:** Build the AI subsystem that identifies abnormal
behaviour, classifies faults, and explains likely causes.

Tasks:

-   [ ] Define the initial set of vehicle faults the project will
    support.
-   [ ] Establish normal operating behaviour for selected vehicle
    signals.
-   [ ] Prepare labelled healthy and faulty datasets, working with
    Member 1.
-   [ ] Develop rule-based baseline diagnostics.
-   [ ] Implement anomaly detection.
-   [ ] Implement fault classification.
-   [ ] Investigate faults that may not produce standard diagnostic
    trouble codes (DTCs).
-   [ ] Develop root-cause identification using signal relationships and
    diagnostic evidence.
-   [ ] Estimate fault severity and model confidence.
-   [ ] Generate understandable diagnostic results and reports.
-   [ ] Compare candidate models using appropriate evaluation metrics.
-   [ ] Package the selected model for integration and real-time
    inference.

**Expected deliverables:**

-   Prepared diagnostic dataset and label definitions.
-   Baseline rule-based diagnostic module.
-   Trained anomaly detection model.
-   Fault classification model.
-   Root-cause analysis module.
-   Diagnostic report output with evidence and confidence.

### Member 3 --- ECU Calibration, Remapping and Hot Calibration

**Objective:** Develop a controlled calibration workflow that identifies
calibration-related issues and demonstrates supported online calibration
on a compatible test ECU.

Tasks:

-   [x] Study the target ECU's supported calibration and measurement
    capabilities.
-   [x] Identify the calibration parameters relevant to the project's
    selected use cases.
-   [x] Establish the relationship between diagnosed faults and
    potentially relevant calibration parameters.
-   [ ] Distinguish calibration faults from hardware, wiring, sensor,
    and mechanical faults.
-   [ ] Develop a calibration recommendation interface.
-   [ ] Develop candidate calibration optimization methods for offline
    evaluation.
-   [ ] Validate proposed calibration changes using simulation or an
    approved test environment.
-   [ ] Implement calibration metadata and version tracking.
-   [ ] Investigate the target ECU's authorized XCP measurement and
    calibration support.
-   [ ] Demonstrate online calibration only where the ECU explicitly
    supports it.
-   [ ] Verify calibration integrity, compatibility, and update status.
-   [ ] Develop a recovery procedure using the ECU's documented and
    supported mechanisms.

**Expected deliverables:**

-   Target ECU capability and compatibility report.
-   Fault-to-calibration parameter mapping for supported use cases.
-   Calibration recommendation module.
-   Offline calibration evaluation or simulation workflow.
-   XCP communication prototype, if supported by the selected ECU.
-   Bench demonstration of supported online calibration, if available.
-   Calibration verification and recovery procedure.

**Important scope boundary:** Do not assume every ECU supports hot
calibration or calibration-page switching. Do not perform arbitrary live
memory writes. If the selected ECU does not support online calibration,
document the limitation and demonstrate the workflow using a suitable
development ECU or simulator.

### Member 4 --- Safety, Generalization and System Integration

**Objective:** Ensure the system is robust across supported conditions,
prevent unsafe calibration actions, and integrate the modules into a
complete demonstrator.

Tasks:

-   [ ] Define system-level requirements and interfaces with all team
    members.
-   [ ] Establish dataset splitting rules to prevent data leakage.
-   [ ] Evaluate model performance on vehicles, trips, or operating
    conditions excluded from training.
-   [ ] Help assess cross-vehicle generalization and domain differences.
-   [ ] Investigate out-of-distribution detection for unfamiliar
    conditions.
-   [ ] Coordinate model benchmarking with Member 2.
-   [ ] Define hard safety constraints for each supported calibration
    use case with Member 3.
-   [ ] Implement deterministic checks that can reject unsafe or
    incompatible calibration proposals.
-   [ ] Implement authorization and approval requirements.
-   [ ] Define safe handling of communication loss and interrupted
    updates.
-   [ ] Coordinate rollback and recovery validation.
-   [ ] Implement post-calibration monitoring requirements.
-   [ ] Integrate the acquisition, diagnosis, calibration, and safety
    modules.
-   [ ] Coordinate dashboard and end-to-end testing.
-   [ ] Produce the final system validation and performance report.

**Expected deliverables:**

-   Dataset and generalization evaluation plan.
-   Cross-vehicle or cross-condition test report.
-   Safety requirements and constraint checks.
-   Authorization and audit mechanism.
-   Failure handling and recovery test report.
-   Integrated system and dashboard.
-   End-to-end demonstration and final validation report.

------------------------------------------------------------------------

## 2. Shared responsibilities and handoffs

Some work requires close collaboration. The following handoffs should be agreed upon early.

| Collaboration | Shared responsibility | Output |
| :--- | :--- | :--- |
| Members 1 and 2 | Dataset collection, signal selection, data labels | Consistent diagnostic dataset |
| Members 1 and 4 | Data interfaces, timing, data-quality and latency tests | Verified real-time data interface |
| Members 2 and 3 | Diagnostic output and calibration recommendation interface | Fault-to-calibration handoff |
| Members 3 and 4 | Calibration limits, authorization, verification and recovery | Safety-controlled calibration workflow |
| Members 2 and 4 | Model evaluation, generalization and uncertainty | Validated diagnostic model |
| All members | Integration, bench testing and demonstration | Complete working prototype |


### Required module interfaces

Agree on these interfaces before implementation:

1.  **Member 1 → Member 2:** Timestamped, decoded vehicle signals,
    signal-quality indicators, and vehicle/ECU metadata.
2.  **Member 2 → Member 3:** Fault category, supporting signals,
    probable causes, confidence, and whether calibration is a plausible
    remedy.
3.  **Member 3 → Member 4:** Candidate calibration package, target ECU
    compatibility information, intended effect, and validation evidence.
4.  **Member 4 → Member 3:** Authorization or rejection decision,
    constraint violations, and required recovery conditions.
5.  **All modules → Integration:** Health status, logs, errors, version
    information, and measurable performance data.

------------------------------------------------------------------------
## 4. Final project acceptance criteria

The project should not be considered complete until the team can
demonstrate the following:

-   [ ] **Live data acquisition:** Capture and decode CAN data from a
    supported vehicle or bench setup.
-   [ ] **Reliable processing:** Process timestamped signals with
    measured latency and data-quality checks.
-   [ ] **Fault detection:** Detect a defined set of abnormal
    conditions.
-   [ ] **Fault diagnosis:** Classify supported faults and provide
    evidence for likely causes.
-   [ ] **Diagnostic uncertainty:** Report confidence and avoid
    unsupported conclusions.
-   [ ] **Generalization:** Evaluate on held-out trips, vehicles, or
    operating conditions, as applicable.
-   [ ] **Calibration decision:** Distinguish calibration-related issues
    from faults requiring physical repair.
-   [ ] **Calibration recommendation:** Produce a candidate change for a
    supported, validated use case.
-   [ ] **Safety validation:** Reject incompatible, unauthorized, or
    out-of-limit proposals.
-   [ ] **Hot calibration demonstration:** Demonstrate a documented
    online calibration capability on a compatible test ECU, if
    supported.
-   [ ] **Recovery:** Demonstrate the documented recovery procedure
    after a failed or rejected update.
-   [ ] **End-to-end integration:** Show the complete flow from CAN
    acquisition to diagnosis and safety-controlled calibration workflow.

------------------------------------------------------------------------
### Final system workflow
```mermaid
flowchart TD
    A([CAN Data Acquisition]) --> B[Signal Decoding]
    B --> C[Real-Time Processing]
    C --> D[AI Fault Detection]
    D --> E[Root-Cause Identification]
    E --> F{Calibration Suitability Check}
    F -->|Suitable| G[Calibration Recommendation]
    G --> H{Safety Validation}
    H -->|Approved| I[Authorized ECU Calibration]
    I --> J([Verification and Monitoring])
```

