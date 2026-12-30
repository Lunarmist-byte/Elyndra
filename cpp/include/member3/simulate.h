#ifndef MEMBER3_SIMULATE_H
#define MEMBER3_SIMULATE_H

#include "calibration.h"

#include <cmath>
#include <cstring>

namespace member3 {

constexpr double DEFAULT_SIDE_EFFECT_THRESHOLD = 0.05;

struct CouplingEntry {
    char source[MAX_PARAMETER_NAME_LEN] = {};
    char target[MAX_PARAMETER_NAME_LEN] = {};
    double factor = 0.0;
    bool used = false;
};

struct CheckResult {
    char name[128] = {};
    bool passed = false;
    char note[128] = {};
};

struct SideEffect {
    char parameter[MAX_PARAMETER_NAME_LEN] = {};
    double delta = 0.0;
    char note[256] = {};
};

struct SimulationResult {
    bool passed = false;
    double before[MAX_MODEL_PARAMETERS] = {};
    double after[MAX_MODEL_PARAMETERS] = {};
    char before_names[MAX_MODEL_PARAMETERS][MAX_PARAMETER_NAME_LEN] = {};
    char after_names[MAX_MODEL_PARAMETERS][MAX_PARAMETER_NAME_LEN] = {};
    uint32_t num_parameters = 0;
    double deltas[MAX_MODEL_PARAMETERS] = {};
    CheckResult checks[MAX_VALIDATION_CRITERIA * MAX_CHANGES_PER_PACKAGE] = {};
    uint32_t num_checks = 0;
    SideEffect side_effects[MAX_MODEL_PARAMETERS] = {};
    uint32_t num_side_effects = 0;
    char reason[256] = {};
};

/*
 * Simulator - offline calibration evaluation against a signal model.
 * Models signal coupling to catch cross-parameter regressions before
 * any ECU write. All coupling factors are injectable; nothing is guessed.
 */
class Simulator {
public:
    explicit Simulator(double side_effect_threshold = DEFAULT_SIDE_EFFECT_THRESHOLD)
        : side_effect_threshold_(side_effect_threshold) {}

    // Add/update a parameter in the simulation model
    void add_parameter(const char* name, double value) noexcept {
        for (uint32_t i = 0; i < MAX_MODEL_PARAMETERS; ++i) {
            if (!model_used_[i]) {
                std::strncpy(model_names_[i], name,
                             MAX_PARAMETER_NAME_LEN - 1);
                model_names_[i][MAX_PARAMETER_NAME_LEN - 1] = '\0';
                model_values_[i] = value;
                model_used_[i] = true;
                return;
            }
        }
    }

    [[nodiscard]] double get_parameter(
        const char* name) const noexcept {
        for (uint32_t i = 0; i < MAX_MODEL_PARAMETERS; ++i) {
            if (model_used_[i] &&
                std::strcmp(model_names_[i], name) == 0) {
                return model_values_[i];
            }
        }
        return 0.0;
    }

    void set_parameter(const char* name, double value) noexcept {
        for (uint32_t i = 0; i < MAX_MODEL_PARAMETERS; ++i) {
            if (model_used_[i] &&
                std::strcmp(model_names_[i], name) == 0) {
                model_values_[i] = value;
                return;
            }
        }
        add_parameter(name, value);
    }

    void add_coupling(const char* source, const char* target,
                      double factor) noexcept {
        for (uint32_t i = 0; i < MAX_COUPLING_ENTRIES; ++i) {
            if (!couplings_[i].used) {
                std::strncpy(couplings_[i].source, source,
                             MAX_PARAMETER_NAME_LEN - 1);
                couplings_[i].source[MAX_PARAMETER_NAME_LEN - 1] = '\0';
                std::strncpy(couplings_[i].target, target,
                             MAX_PARAMETER_NAME_LEN - 1);
                couplings_[i].target[MAX_PARAMETER_NAME_LEN - 1] = '\0';
                couplings_[i].factor = factor;
                couplings_[i].used = true;
                return;
            }
        }
    }

    // Evaluate a calibration package against the model
    [[nodiscard]] SimulationResult evaluate(const Package& pkg) noexcept {
        SimulationResult result;

        // Copy before state
        result.num_parameters = 0;
        for (uint32_t i = 0; i < MAX_MODEL_PARAMETERS; ++i) {
            if (model_used_[i]) {
                std::strncpy(result.before_names[result.num_parameters],
                             model_names_[i], MAX_PARAMETER_NAME_LEN - 1);
                result.before_names[result.num_parameters]
                    [MAX_PARAMETER_NAME_LEN - 1] = '\0';
                result.before[result.num_parameters] = model_values_[i];
                result.after[result.num_parameters] = model_values_[i];
                result.deltas[result.num_parameters] = 0.0;
                result.num_parameters++;
            }
        }

        // Apply primary changes with rate-limit clamping
        for (uint32_t ci = 0; ci < pkg.num_changes; ++ci) {
            const auto& ch = pkg.changes[ci];
            double max_delta = (ch.max_delta > 0.0) ? ch.max_delta :
                               (ch.max_val - ch.min_val);

            int32_t param_idx = -1;
            for (uint32_t i = 0; i < MAX_MODEL_PARAMETERS; ++i) {
                if (model_used_[i] &&
                    std::strcmp(model_names_[i], ch.parameter) == 0) {
                    param_idx = static_cast<int32_t>(i);
                    break;
                }
            }

            double old_val = ch.old_value;
            if (param_idx >= 0) old_val = model_values_[param_idx];

            double new_val = old_val;
            switch (ch.adjustment_type) {
                case AdjustmentType::Scale:
                    new_val = old_val * ch.new_value;
                    break;
                case AdjustmentType::Shift:
                case AdjustmentType::Offset:
                case AdjustmentType::Additive: {
                    double delta = ch.new_value - old_val;
                    if (delta > max_delta) delta = max_delta;
                    if (delta < -max_delta) delta = -max_delta;
                    new_val = old_val + delta;
                    break;
                }
                case AdjustmentType::Target:
                    new_val = ch.new_value;
                    break;
                case AdjustmentType::Reset:
                    new_val = 0.0;
                    break;
                default:
                    break;
            }

            // Clamp to bounds
            if (new_val < ch.min_val) new_val = ch.min_val;
            if (new_val > ch.max_val) new_val = ch.max_val;

            if (param_idx >= 0) {
                model_values_[param_idx] = new_val;
                result.after[param_idx] = new_val;
            }
        }

        // Apply coupling side-effects
        for (uint32_t ci = 0; ci < pkg.num_changes; ++ci) {
            const auto& ch = pkg.changes[ci];
            double new_val = 0.0;
            double old_val = ch.old_value;
            for (uint32_t i = 0; i < MAX_MODEL_PARAMETERS; ++i) {
                if (model_used_[i] &&
                    std::strcmp(model_names_[i], ch.parameter) == 0) {
                    new_val = model_values_[i];
                    old_val = ch.old_value;
                    break;
                }
            }

            for (uint32_t c = 0; c < MAX_COUPLING_ENTRIES; ++c) {
                if (!couplings_[c].used) continue;
                if (std::strcmp(couplings_[c].source, ch.parameter) != 0) continue;

                for (uint32_t i = 0; i < MAX_MODEL_PARAMETERS; ++i) {
                    if (!model_used_[i]) continue;
                    if (std::strcmp(model_names_[i], couplings_[c].target) != 0)
                        continue;

                    double shift = (new_val - old_val) * couplings_[c].factor;
                    if (std::fabs(shift) > 1e-9) {
                        double prev = model_values_[i];
                        model_values_[i] = prev + shift;
                        result.after[i] = model_values_[i];

                        bool is_primary = false;
                        for (uint32_t cj = 0; cj < pkg.num_changes; ++cj) {
                            if (std::strcmp(pkg.changes[cj].parameter,
                                            couplings_[c].target) == 0) {
                                is_primary = true;
                                break;
                            }
                        }

                        if (!is_primary &&
                            std::fabs(shift) > side_effect_threshold_) {
                            if (result.num_side_effects < MAX_MODEL_PARAMETERS) {
                                auto& se = result.side_effects[result.num_side_effects++];
                                std::strncpy(se.parameter, couplings_[c].target,
                                             MAX_PARAMETER_NAME_LEN - 1);
                                se.parameter[MAX_PARAMETER_NAME_LEN - 1] = '\0';
                                se.delta = shift;
                                std::snprintf(se.note, 256,
                                    "coupled from %s (factor %.3f)",
                                    ch.parameter, couplings_[c].factor);
                            }
                        }
                    }
                }
            }
        }

        // Compute deltas
        for (uint32_t i = 0; i < result.num_parameters; ++i) {
            result.deltas[i] = result.after[i] - result.before[i];
        }

        // Check validation criteria
        result.num_checks = 0;
        bool all_passed = (pkg.num_changes > 0);
        for (uint32_t ci = 0; ci < pkg.num_changes; ++ci) {
            const auto& ch = pkg.changes[ci];
            for (uint32_t vi = 0; vi < ch.num_validation_criteria; ++vi) {
                if (result.num_checks >=
                    MAX_VALIDATION_CRITERIA * MAX_CHANGES_PER_PACKAGE)
                    break;

                auto& check = result.checks[result.num_checks++];
                std::strncpy(check.name, ch.validation_criteria[vi], 127);
                check.name[127] = '\0';

                double delta = 0.0;
                for (uint32_t i = 0; i < result.num_parameters; ++i) {
                    if (std::strcmp(result.before_names[i], ch.parameter) == 0) {
                        delta = result.deltas[i];
                        break;
                    }
                }

                bool moved = (std::fabs(delta) > 1e-6);
                check.passed = moved;
                std::strncpy(check.note,
                    moved ? "parameter adjusted" : "no change", 127);
                check.note[127] = '\0';
                if (!moved) all_passed = false;
            }
        }

        result.passed = all_passed;
        std::strncpy(result.reason,
            all_passed ? "Offline simulation complete."
                       : "Some validation criteria not met.", 255);
        result.reason[255] = '\0';

        return result;
    }

private:
    char model_names_[MAX_MODEL_PARAMETERS][MAX_PARAMETER_NAME_LEN] = {};
    double model_values_[MAX_MODEL_PARAMETERS] = {};
    bool model_used_[MAX_MODEL_PARAMETERS] = {};

    CouplingEntry couplings_[MAX_COUPLING_ENTRIES] = {};
    double side_effect_threshold_;
};

} // namespace member3

#endif // MEMBER3_SIMULATE_H
