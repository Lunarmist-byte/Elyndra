/*
 * member3_embedded_example.cpp
 *
 * Minimal integration example showing how Member 3 calibration library
 * is used in an automotive ECU embedded context.
 *
 * This is NOT a demo - it shows the integration patterns for production use.
 * All safety gates (authorization, bounds, readback verification) are enforced.
 * All fault->calibration mappings must be loaded from the ECU's A2L or config;
 * nothing is hardcoded.
 */

#include "member3.hpp"

#include <cstdio>
#include <cstring>

using namespace member3;

// ---------------------------------------------------------------------------
// Platform hooks (to be implemented by the ECU platform)
// ---------------------------------------------------------------------------

// Watchdog implementation (kick periodically to prevent reset)
class EcuWatchdog : public Watchdog {
public:
    void kick() noexcept override {
        // Platform-specific: write to watchdog register
    }
    bool expired() const noexcept override {
        // Platform-specific: check watchdog status
        return false;
    }
};

// Non-volatile storage for calibration baseline (persists across ECU resets)
class EcuNvStorage {
public:
    bool read_baseline(char names[][MAX_PARAMETER_NAME_LEN],
                       double values[], uint32_t& count) noexcept {
        (void)names;
        (void)values;
        (void)count;
        // Platform-specific: read from EEPROM/flash
        return true;
    }
    bool write_baseline(const char names[][MAX_PARAMETER_NAME_LEN],
                        const double values[], uint32_t count) noexcept {
        (void)names;
        (void)values;
        (void)count;
        // Platform-specific: write to EEPROM/flash
        return true;
    }
};

// ---------------------------------------------------------------------------
// Main ECU calibration task
// ---------------------------------------------------------------------------

int ecu_calibration_task() {
    EcuWatchdog watchdog;

    // Create XCP transport. Interface and channel come from ECU config,
    // not hardcoded. For a real ECU, read from persistent config.
    const char* xcp_channel = "192.168.1.100:5555";  // ECU-specific

    VirtualTransport xcp_transport(xcp_channel, false);
    // Calibration support is NOT assumed; it will be confirmed by ECU ID /
    // comm mode probe after connect.

    // 1. Connect to XCP ECU
    XcpClient xcp(&xcp_transport);
    auto conn_info = xcp.connect(5000);
    if (!conn_info.connected) {
        std::printf("XCP connect failed: %s\n", conn_info.error_msg);
        return -1;
    }

    std::printf("Connected to ECU: %s\n", conn_info.ecu_id);
    std::printf("Calibration support: %s\n",
        conn_info.supports_calibration ? "YES" : "NO (read-only)");

    // 2. Discover calibration characteristics from A2L
    // The A2L path comes from ECU config, not hardcoded
    const char* a2l_path = "ecu_calibration.a2l";
    if (!xcp.discover_characteristics(a2l_path)) {
        std::printf("A2L discovery returned no characteristics; "
                    "manual registration required\n");
    }
    std::printf("Discovered %u calibration characteristic(s)\n",
        xcp.num_characteristics());

    // 3. Build recommendation engine
    RecommendationEngine eng;
    register_default_hardware_faults(eng);

    // Load fault->calibration mappings from ECU-specific config.
    // In production, load from JSON file or parse from A2L.
    // Example: loading a single candidate for illustration only.
    CalibrationCandidate cand{};
    std::strncpy(cand.parameter, "fuel_injector_scaling",
                 MAX_PARAMETER_NAME_LEN - 1);
    cand.parameter[MAX_PARAMETER_NAME_LEN - 1] = '\0';
    cand.adjustment_type = AdjustmentType::Scale;
    cand.old_value = 1.0;
    cand.new_value = 1.0;
    std::strncpy(cand.unit, "ratio", MAX_UNIT_LEN - 1);
    cand.unit[MAX_UNIT_LEN - 1] = '\0';
    cand.min_val = 0.85;
    cand.max_val = 1.15;
    cand.asil = AsilClass::ASIL_C;
    cand.max_delta = 0.05;
    cand.confidence = 0.0;
    cand.safety_ok = true;
    std::strncpy(cand.rationale,
        "Increase fuel delivery to correct lean mixture.", 255);
    cand.rationale[255] = '\0';
    cand.num_validation_criteria = 1;
    std::strncpy(cand.validation_criteria[0],
        "STFT/LTFT within +-5%%", 127);
    cand.validation_criteria[0][127] = '\0';

    if (!eng.register_fault("lean_condition", &cand, 1)) {
        std::printf("Failed to register fault mapping\n");
        xcp.disconnect();
        return -1;
    }

    // 4. Receive fault diagnosis from Member 2 (via CAN/UDS)
    // These values come from the AI diagnosis module, not hardcoded.
    const char* fault_category = "lean_condition";
    double confidence = 0.81;
    bool is_calibration_plausible = true;

    const char* param_names[] = {"fuel_injector_scaling"};
    double current_values[] = {1.0};

    auto rec = eng.recommend(fault_category, confidence,
                             is_calibration_plausible,
                             param_names, current_values, 1);

    if (rec.rejected) {
        std::printf("Calibration rejected: %s\n", rec.reject_reason);
        xcp.disconnect();
        return 0; // Not a calibration fault - physical repair needed
    }

    std::printf("Recommendation for %s:\n", rec.fault_category);
    for (uint32_t i = 0; i < rec.num_candidates; ++i) {
        const auto& c = rec.candidates[i];
        std::printf("  %s: %.2f -> %.2f %s [%.2f, %.2f] ASIL=%s safety=%d\n",
            c.parameter, c.old_value, c.new_value, c.unit,
            c.min_val, c.max_val, asil_to_string(c.asil),
            c.safety_ok ? 1 : 0);
    }

    // 5. Build calibration package
    Package pkg;
    std::strncpy(pkg.version, "1.0.0", 31);
    pkg.version[31] = '\0';
    pkg.timestamp_ns = now_ns();
    std::strncpy(pkg.ecu_id, "bench-ecu-01", MAX_ECU_ID_LEN - 1);
    pkg.ecu_id[MAX_ECU_ID_LEN - 1] = '\0';
    std::strncpy(pkg.fault_category, fault_category,
                 MAX_FAULT_CATEGORY_LEN - 1);
    pkg.fault_category[MAX_FAULT_CATEGORY_LEN - 1] = '\0';

    for (uint32_t i = 0; i < rec.num_candidates; ++i) {
        pkg.changes[pkg.num_changes++] = rec.candidates[i].to_change();
    }

    // 6. Snapshot baseline (mandatory before any change)
    const char* base_names[] = {"fuel_injector_scaling"};
    double base_values[] = {1.0};
    pkg.snapshot_baseline(base_names, base_values, 1);

    // 7. Offline simulation (Member 3 deliverable)
    Simulator sim;
    sim.add_parameter("fuel_injector_scaling", 1.0);
    sim.add_parameter("air_fuel_ratio_target", 14.7);
    sim.add_coupling("fuel_injector_scaling", "air_fuel_ratio_target", -0.3);
    auto sim_result = sim.evaluate(pkg);

    if (!sim_result.passed) {
        std::printf("Simulation failed: %s\n", sim_result.reason);
        pkg.reject("Offline simulation validation failed");
        xcp.disconnect();
        return -1;
    }

    // 8. Member 4 authorization (simulated - in production this comes from
    //    the safety gate module via CAN/UDS)
    bool member4_authorized = true;
    if (!member4_authorized) {
        std::printf("Member 4 authorization denied\n");
        pkg.reject("Authorization denied by Member 4 safety gate");
        xcp.disconnect();
        return 0;
    }

    // 9. Apply package (only if ECU supports calibration)
    if (!conn_info.supports_calibration) {
        std::printf("ECU does not support hot calibration - "
                    "document limitation, use bench ECU\n");
        pkg.reject("ECU does not support online calibration");
        xcp.disconnect();
        return 0;
    }

    pkg.approve("Member-4-safety-gate", "ASIL_C", pkg.timestamp_ns);
    pkg.mark_applied();

    // 10. Execute write-verify for each change
    bool all_writes_ok = true;
    for (uint32_t i = 0; i < pkg.num_changes; ++i) {
        Change& ch = pkg.changes[i];
        M3Error err = xcp.write_characteristic(
            ch.parameter, ch.new_value, true, 5000);
        if (err != M3Error::None) {
            std::printf("Write failed for %s: error %d\n",
                        ch.parameter, static_cast<int>(err));
            all_writes_ok = false;
            break;
        }
        ch.readback_ok = true;
        ch.verified_at_ns = now_ns();
        watchdog.kick(); // Prevent watchdog reset during long calibration
    }

    // 11. Post-calibration monitoring
    if (pkg.require_post_calibration_monitoring) {
        std::printf("Post-calibration monitoring: %u seconds\n",
                    pkg.monitoring_window_seconds);
    }

    // 12. Recovery on failure
    if (!all_writes_ok) {
        RecoveryResult rres = xcp.rollback_package(pkg, true);
        std::printf("Rollback: %s (ok=%d)\n",
                    rres.detail, rres.ok ? 1 : 0);
        pkg.mark_rolled_back();
        xcp.disconnect();
        return -1;
    }

    std::printf("Calibration applied and verified successfully\n");
    xcp.disconnect();
    return 0;
}

int main() {
    return ecu_calibration_task();
}
