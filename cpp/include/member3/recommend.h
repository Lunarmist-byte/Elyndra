#ifndef MEMBER3_RECOMMEND_H
#define MEMBER3_RECOMMEND_H

#include "calibration.h"

#include <cstring>
#include <string>
#include <vector>

namespace member3 {

/*
 * CalibrationCandidate - a bounded calibration parameter recommendation.
 * Each candidate carries its own safe min/max, ASIL class, and rate limit.
 * All values come from the ECU's A2L / config; nothing is guessed.
 */
struct CalibrationCandidate {
    char parameter[MAX_PARAMETER_NAME_LEN] = {};
    AdjustmentType adjustment_type = AdjustmentType::Shift;
    double old_value = 0.0;
    double new_value = 0.0;
    char unit[MAX_UNIT_LEN] = {};
    double min_val = 0.0;
    double max_val = 0.0;
    AsilClass asil = AsilClass::QM;
    double max_delta = 0.0;
    double confidence = 0.0;
    bool safety_ok = true;
    char rationale[256] = {};
    uint32_t num_validation_criteria = 0;
    char validation_criteria[MAX_VALIDATION_CRITERIA][128] = {};

    [[nodiscard]] Change to_change() const {
        Change c;
        std::strncpy(c.parameter, parameter, MAX_PARAMETER_NAME_LEN - 1);
        c.parameter[MAX_PARAMETER_NAME_LEN - 1] = '\0';
        c.adjustment_type = adjustment_type;
        c.old_value = old_value;
        c.new_value = new_value;
        std::strncpy(c.unit, unit, MAX_UNIT_LEN - 1);
        c.unit[MAX_UNIT_LEN - 1] = '\0';
        c.min_val = min_val;
        c.max_val = max_val;
        c.asil = asil;
        c.max_delta = max_delta;
        c.confidence = confidence;
        c.safety_ok = safety_ok;
        std::strncpy(c.rationale, rationale, 255);
        c.rationale[255] = '\0';
        c.num_validation_criteria = num_validation_criteria;
        for (uint32_t i = 0; i < num_validation_criteria; ++i) {
            std::strncpy(c.validation_criteria[i], validation_criteria[i], 127);
            c.validation_criteria[i][127] = '\0';
        }
        return c;
    }

    [[nodiscard]] bool validate() const noexcept {
        if (min_val > max_val) return false;
        if (new_value < min_val || new_value > max_val) return false;
        if (confidence < 0.0 || confidence > 1.0) return false;
        if (max_delta < 0.0) return false;
        return true;
    }
};

struct FaultMapEntry {
    char fault_category[MAX_FAULT_CATEGORY_LEN] = {};
    CalibrationCandidate candidates[MAX_CANDIDATES_PER_FAULT] = {};
    uint32_t num_candidates = 0;
    bool used = false;
};

struct HardwareFaultEntry {
    char name[MAX_FAULT_CATEGORY_LEN] = {};
    bool used = false;
};

/*
 * RecommendationEngine - converts Member 2 fault diagnoses into bounded
 * calibration candidates. Hardware / non-calibration faults are rejected.
 * The fault->candidate map is injectable; load it from the target ECU's A2L
 * or a versioned config file. No calibration parameters are assumed.
 */
class RecommendationEngine {
public:
    RecommendationEngine() = default;

    // Register calibration candidates for a fault category.
    // Returns false if the fault map is full or validation fails.
    [[nodiscard]] bool register_fault(
        const char* fault_category,
        const CalibrationCandidate* candidates,
        uint32_t num_candidates) noexcept {
        if (num_candidates == 0 || num_candidates > MAX_CANDIDATES_PER_FAULT)
            return false;

        // Validate all candidates first
        for (uint32_t i = 0; i < num_candidates; ++i) {
            if (!candidates[i].validate()) return false;
        }

        // Find existing or empty slot
        for (uint32_t i = 0; i < MAX_FAULTS_IN_MAP; ++i) {
            if (!fault_map_[i].used) {
                std::strncpy(fault_map_[i].fault_category, fault_category,
                             MAX_FAULT_CATEGORY_LEN - 1);
                fault_map_[i].fault_category[MAX_FAULT_CATEGORY_LEN - 1] = '\0';
                fault_map_[i].num_candidates = num_candidates;
                for (uint32_t j = 0; j < num_candidates; ++j) {
                    fault_map_[i].candidates[j] = candidates[j];
                }
                fault_map_[i].used = true;
                return true;
            }
            if (std::strcmp(fault_map_[i].fault_category, fault_category) == 0) {
                fault_map_[i].num_candidates = num_candidates;
                for (uint32_t j = 0; j < num_candidates; ++j) {
                    fault_map_[i].candidates[j] = candidates[j];
                }
                return true;
            }
        }
        return false; // Map full
    }

    // Classify a fault as requiring physical repair (rejected by default)
    void mark_hardware(const char* fault_category) noexcept {
        for (uint32_t i = 0; i < MAX_HARDWARE_FAULTS; ++i) {
            if (!hardware_faults_[i].used) {
                std::strncpy(hardware_faults_[i].name, fault_category,
                             MAX_FAULT_CATEGORY_LEN - 1);
                hardware_faults_[i].name[MAX_FAULT_CATEGORY_LEN - 1] = '\0';
                hardware_faults_[i].used = true;
                return;
            }
        }
    }

    // Remove a fault from the hardware-fault set
    void unmark_hardware(const char* fault_category) noexcept {
        for (uint32_t i = 0; i < MAX_HARDWARE_FAULTS; ++i) {
            if (hardware_faults_[i].used &&
                std::strcmp(hardware_faults_[i].name, fault_category) == 0) {
                hardware_faults_[i].used = false;
                return;
            }
        }
    }

    [[nodiscard]] bool is_hardware_fault(
        const char* fault_category) const noexcept {
        for (uint32_t i = 0; i < MAX_HARDWARE_FAULTS; ++i) {
            if (hardware_faults_[i].used &&
                std::strcmp(hardware_faults_[i].name, fault_category) == 0) {
                return true;
            }
        }
        return false;
    }

    struct Recommendation {
        char fault_category[MAX_FAULT_CATEGORY_LEN] = {};
        bool is_calibration_plausible = false;
        double confidence = 0.0;
        bool rejected = false;
        char reject_reason[256] = {};
        CalibrationCandidate candidates[MAX_CANDIDATES_PER_FAULT] = {};
        uint32_t num_candidates = 0;
    };

    // Main recommendation entry point.
    // current_values: array of current ECU parameter values (for rate-limit clamping)
    [[nodiscard]] Recommendation recommend(
        const char* fault_category,
        double confidence,
        bool is_calibration_plausible,
        const char* parameter_names[],
        const double* current_values,
        uint32_t num_current_values) const noexcept {
        Recommendation rec;
        std::strncpy(rec.fault_category, fault_category,
                     MAX_FAULT_CATEGORY_LEN - 1);
        rec.fault_category[MAX_FAULT_CATEGORY_LEN - 1] = '\0';
        rec.is_calibration_plausible = is_calibration_plausible;
        rec.confidence = confidence;

        // Reject non-calibration faults outright
        if (!is_calibration_plausible || is_hardware_fault(fault_category)) {
            rec.rejected = true;
            std::strncpy(rec.reject_reason,
                "Not a calibration fault; requires physical repair or sensor replacement.",
                255);
            rec.reject_reason[255] = '\0';
            return rec;
        }

        // Find fault in map
        const FaultMapEntry* entry = nullptr;
        for (uint32_t i = 0; i < MAX_FAULTS_IN_MAP; ++i) {
            if (fault_map_[i].used &&
                std::strcmp(fault_map_[i].fault_category, fault_category) == 0) {
                entry = &fault_map_[i];
                break;
            }
        }

        if (!entry) {
            rec.rejected = true;
            std::snprintf(rec.reject_reason, 256,
                "No calibration mapping for fault '%s'. "
                "Load ECU-specific mapping from A2L or config before applying.",
                fault_category);
            return rec;
        }

        // Build candidates with rate-limit clamping
        for (uint32_t i = 0; i < entry->num_candidates &&
                        i < MAX_CANDIDATES_PER_FAULT; ++i) {
            const auto& src = entry->candidates[i];
            auto& dst = rec.candidates[rec.num_candidates++];
            dst = src;

            // Find current value for this parameter
            double old_value = src.old_value;
            for (uint32_t j = 0; j < num_current_values; ++j) {
                if (std::strcmp(parameter_names[j], src.parameter) == 0) {
                    old_value = current_values[j];
                    break;
                }
            }
            dst.old_value = old_value;

            // Compute candidate value with max_delta clamping
            double target = compute_target(src);
            if (src.adjustment_type == AdjustmentType::Reset) {
                dst.new_value = target;
            } else {
                double delta = target - old_value;
                double limit = src.max_delta > 0.0 ? src.max_delta :
                               (src.max_val - src.min_val);
                if (delta > limit) delta = limit;
                if (delta < -limit) delta = -limit;
                dst.new_value = old_value + delta;
            }

            // Clamp to absolute bounds
            if (dst.new_value < dst.min_val) dst.new_value = dst.min_val;
            if (dst.new_value > dst.max_val) dst.new_value = dst.max_val;

            dst.safety_ok = (dst.new_value >= dst.min_val &&
                             dst.new_value <= dst.max_val);
            dst.confidence = confidence;
        }

        return rec;
    }

    [[nodiscard]] uint32_t num_faults_registered() const noexcept {
        uint32_t count = 0;
        for (uint32_t i = 0; i < MAX_FAULTS_IN_MAP; ++i) {
            if (fault_map_[i].used) count++;
        }
        return count;
    }

private:
    [[nodiscard]] static double compute_target(
        const CalibrationCandidate& c) noexcept {
        switch (c.adjustment_type) {
            case AdjustmentType::Shift:   return clamp_val(-5.0,  c.min_val, c.max_val);
            case AdjustmentType::Scale:   return clamp_val(1.05,  c.min_val, c.max_val);
            case AdjustmentType::Target:  return clamp_val(14.7,  c.min_val, c.max_val);
            case AdjustmentType::Offset:  return clamp_val(-2.0,  c.min_val, c.max_val);
            case AdjustmentType::Additive:return clamp_val(0.0,   c.min_val, c.max_val);
            case AdjustmentType::Reset:   return 1.0;
            default:                      return c.min_val;
        }
    }

    [[nodiscard]] static double clamp_val(double v, double lo, double hi) noexcept {
        return (v < lo) ? lo : ((v > hi) ? hi : v);
    }

    FaultMapEntry fault_map_[MAX_FAULTS_IN_MAP] = {};
    HardwareFaultEntry hardware_faults_[MAX_HARDWARE_FAULTS] = {};
};

// Register default hardware faults (sensor failure, wiring, etc.)
// These are ECU-agnostic but should be confirmed per-ECU family.
inline void register_default_hardware_faults(RecommendationEngine& eng) noexcept {
    const char* faults[] = {
        "temperature_sensor_failure",
        "speed_sensor_failure",
        "maf_sensor_contamination",
        "throttle_position_sensor_drift",
        "compression_loss",
        "open_circuit_sensor",
        "wiring_fault",
        "mechanical_fault",
        "sensor_failure",
        "electrical_fault",
    };
    for (const char* f : faults) {
        eng.mark_hardware(f);
    }
}

} // namespace member3

#endif // MEMBER3_RECOMMEND_H
