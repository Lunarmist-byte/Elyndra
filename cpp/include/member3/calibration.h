#ifndef MEMBER3_CALIBRATION_H
#define MEMBER3_CALIBRATION_H

#include "config.h"

#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>

namespace member3 {

/*
 * Change - single calibration adjustment with safety metadata.
 * Fixed-size fields for embedded deployment (no std::string in hot path).
 */
struct Change {
    char parameter[MAX_PARAMETER_NAME_LEN] = {};
    AdjustmentType adjustment_type = AdjustmentType::Shift;
    double old_value = 0.0;
    double new_value = 0.0;
    char unit[MAX_UNIT_LEN] = {};
    double min_val = 0.0;
    double max_val = 0.0;
    AsilClass asil = AsilClass::QM;
    char rationale[256] = {};
    bool safety_ok = true;
    double max_delta = 0.0;
    double confidence = 0.0;
    uint64_t applied_at_ns = 0;
    uint64_t verified_at_ns = 0;
    bool readback_ok = false;
    bool has_readback = false;
    uint32_t num_validation_criteria = 0;
    char validation_criteria[MAX_VALIDATION_CRITERIA][128] = {};

    Change() = default;

    [[nodiscard]] bool validate() const noexcept {
        if (min_val > max_val) return false;
        if (new_value < min_val || new_value > max_val) return false;
        if (confidence < 0.0 || confidence > 1.0) return false;
        return true;
    }

    [[nodiscard]] bool in_bounds(double value) const noexcept {
        return value >= min_val && value <= max_val;
    }

    [[nodiscard]] bool delta_within_limit(double old_val, double new_val) const noexcept {
        double delta = new_val - old_val;
        double limit = max_delta > 0.0 ? max_delta : (max_val - min_val);
        return delta >= -limit && delta <= limit;
    }
};

/*
 * Package - versioned, auditable calibration package.
 * Status lifecycle: Proposed -> Approved -> Applied -> RolledBack.
 * Rejected packages cannot be re-applied.
 */
struct Package {
    char version[32] = {};
    uint64_t timestamp_ns = 0;
    char ecu_id[MAX_ECU_ID_LEN] = {};
    char fault_category[MAX_FAULT_CATEGORY_LEN] = {};

    // Baseline snapshot (rollback target)
    struct BaselineEntry {
        char name[MAX_PARAMETER_NAME_LEN] = {};
        double value = 0.0;
        bool used = false;
    };
    BaselineEntry baseline_snapshot[MAX_CHANGES_PER_PACKAGE] = {};
    uint32_t num_baseline_entries = 0;

    Change changes[MAX_CHANGES_PER_PACKAGE] = {};
    uint32_t num_changes = 0;

    PackageStatus status = PackageStatus::Proposed;
    char safety_checks[MAX_SAFETY_CHECKS][128] = {};
    uint32_t num_safety_checks = 0;

    struct Authorization {
        char authorized_by[MAX_ECU_ID_LEN] = {};
        char asil[16] = {};
        uint64_t timestamp_ns = 0;
    };
    Authorization authorizations[MAX_AUTHORIZATIONS] = {};
    uint32_t num_authorizations = 0;

    char rollback_target[32] = {};
    bool has_rollback_target = false;

    bool require_post_calibration_monitoring = true;
    uint32_t monitoring_window_seconds = 300;

    Package() = default;

    [[nodiscard]] bool is_proposed() const noexcept {
        return status == PackageStatus::Proposed;
    }
    [[nodiscard]] bool is_approved() const noexcept {
        return status == PackageStatus::Approved;
    }
    [[nodiscard]] bool is_applied() const noexcept {
        return status == PackageStatus::Applied;
    }
    [[nodiscard]] bool is_rejected() const noexcept {
        return status == PackageStatus::Rejected;
    }
    [[nodiscard]] bool is_rolled_back() const noexcept {
        return status == PackageStatus::RolledBack;
    }

    void snapshot_baseline(const char* names[], const double* values,
                           uint32_t count) noexcept {
        num_baseline_entries =
            (count > MAX_CHANGES_PER_PACKAGE) ? MAX_CHANGES_PER_PACKAGE : count;
        for (uint32_t i = 0; i < num_baseline_entries; ++i) {
            baseline_snapshot[i].used = true;
            std::strncpy(baseline_snapshot[i].name, names[i],
                         MAX_PARAMETER_NAME_LEN - 1);
            baseline_snapshot[i].name[MAX_PARAMETER_NAME_LEN - 1] = '\0';
            baseline_snapshot[i].value = values[i];
        }
        std::strncpy(rollback_target, version, 31);
        rollback_target[31] = '\0';
        has_rollback_target = true;
    }

    void approve(const char* authorized_by, const char* asil_str,
                 uint64_t timestamp_ns) {
        if (status != PackageStatus::Proposed) {
            // In embedded: return error code instead of throwing
            return;
        }
        status = PackageStatus::Approved;
        if (num_authorizations < MAX_AUTHORIZATIONS) {
            auto& auth = authorizations[num_authorizations++];
            std::strncpy(auth.authorized_by, authorized_by, MAX_ECU_ID_LEN - 1);
            auth.authorized_by[MAX_ECU_ID_LEN - 1] = '\0';
            std::strncpy(auth.asil, asil_str, 15);
            auth.asil[15] = '\0';
            auth.timestamp_ns = timestamp_ns;
        }
    }

    void reject(const char* reason) noexcept {
        status = PackageStatus::Rejected;
        if (num_safety_checks < MAX_SAFETY_CHECKS) {
            std::snprintf(safety_checks[num_safety_checks++], 128,
                          "REJECTED: %s", reason);
        }
    }

    void mark_applied() {
        if (status != PackageStatus::Approved) return;
        status = PackageStatus::Applied;
    }

    void mark_rolled_back() noexcept {
        status = PackageStatus::RolledBack;
    }

    [[nodiscard]] const BaselineEntry* find_baseline(
        const char* name) const noexcept {
        for (uint32_t i = 0; i < num_baseline_entries; ++i) {
            if (baseline_snapshot[i].used &&
                std::strcmp(baseline_snapshot[i].name, name) == 0) {
                return &baseline_snapshot[i];
            }
        }
        return nullptr;
    }

    [[nodiscard]] uint32_t compute_crc32() const noexcept {
        // Simple CRC32 for package integrity verification
        uint32_t crc = 0xFFFFFFFFu;
        const uint8_t* data = reinterpret_cast<const uint8_t*>(this);
        std::size_t len = sizeof(Package);
        for (std::size_t i = 0; i < len; ++i) {
            crc ^= data[i];
            for (int b = 0; b < 8; ++b) {
                if (crc & 1u) crc = (crc >> 1) ^ 0xEDB88320u;
                else crc >>= 1;
            }
        }
        return ~crc;
    }
};

inline const char* adjustment_type_to_string(AdjustmentType t) noexcept {
    switch (t) {
        case AdjustmentType::Shift:    return "shift";
        case AdjustmentType::Scale:    return "scale";
        case AdjustmentType::Target:   return "target";
        case AdjustmentType::Offset:   return "offset";
        case AdjustmentType::Additive: return "additive";
        case AdjustmentType::Reset:    return "reset";
        default:                       return "unknown";
    }
}

inline AdjustmentType adjustment_type_from_string(const char* s) noexcept {
    if (std::strcmp(s, "shift") == 0)    return AdjustmentType::Shift;
    if (std::strcmp(s, "scale") == 0)    return AdjustmentType::Scale;
    if (std::strcmp(s, "target") == 0)   return AdjustmentType::Target;
    if (std::strcmp(s, "offset") == 0)   return AdjustmentType::Offset;
    if (std::strcmp(s, "additive") == 0) return AdjustmentType::Additive;
    if (std::strcmp(s, "reset") == 0)    return AdjustmentType::Reset;
    return AdjustmentType::Shift;
}

inline const char* asil_to_string(AsilClass a) noexcept {
    switch (a) {
        case AsilClass::QM:    return "QM";
        case AsilClass::ASIL_A: return "ASIL_A";
        case AsilClass::ASIL_B: return "ASIL_B";
        case AsilClass::ASIL_C: return "ASIL_C";
        case AsilClass::ASIL_D: return "ASIL_D";
        default:               return "QM";
    }
}

inline uint64_t now_ns() noexcept {
    return static_cast<uint64_t>(
        std::chrono::duration_cast<std::chrono::nanoseconds>(
            std::chrono::steady_clock::now().time_since_epoch()).count());
}

} // namespace member3

#endif // MEMBER3_CALIBRATION_H
