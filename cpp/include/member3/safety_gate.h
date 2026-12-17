#ifndef MEMBER3_SAFETY_GATE_H
#define MEMBER3_SAFETY_GATE_H

#include "calibration.h"

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* ========================================================================
 * Member 4 -> Member 3 Safety Gate Interface (C variant)
 *
 * Provides deterministic safety checks for calibration proposals.
 * No dynamic allocation; all buffers are fixed-size for embedded use.
 * ======================================================================== */

/* Authorization levels */
#define M3_AUTH_LEVEL_READONLY       0
#define M3_AUTH_LEVEL_MONITOR        1
#define M3_AUTH_LEVEL_CALIB_ASIL_AB  2
#define M3_AUTH_LEVEL_CALIB_ASIL_CD  3
#define M3_AUTH_LEVEL_EMERGENCY      4

/* Minimum authorization level per ASIL class */
#define M3_ASIL_AUTH_REQ_QM          M3_AUTH_LEVEL_MONITOR
#define M3_ASIL_AUTH_REQ_ASIL_A      M3_AUTH_LEVEL_CALIB_ASIL_AB
#define M3_ASIL_AUTH_REQ_ASIL_B      M3_AUTH_LEVEL_CALIB_ASIL_AB
#define M3_ASIL_AUTH_REQ_ASIL_C      M3_AUTH_LEVEL_CALIB_ASIL_CD
#define M3_ASIL_AUTH_REQ_ASIL_D      M3_AUTH_LEVEL_CALIB_ASIL_CD

/* Compile-time limits for embedded (no dynamic allocation) */
#define M3_MAX_PARAMETERS       16
#define M3_MAX_AUTHORIZATIONS   8
#define M3_MAX_AUDIT_ENTRIES    64
#define M3_MAX_AUTH_LOG_ENTRIES 64
#define M3_MAX_ECU_ID_LEN       64
#define M3_MAX_FAULT_CAT_LEN    64
#define M3_MAX_PARAM_NAME_LEN   64
#define M3_MAX_AUTH_BYTE_LEN    32
#define M3_MAX_DETAIL_LEN       256

/* Error codes (M3Error from config.h) */
/* M3Error::None, NotConnected, NotAuthorized, NotCalibrationEcu,
   OutOfBounds, InvalidParameter, TransportFailure, Timeout,
   ChecksumMismatch, BufferFull, WatchdogExpired, InvalidState,
   MemoryFull */

/* ========================================================================
 * Safety check result
 * ======================================================================== */

typedef struct {
    bool passed;
    uint32_t num_violations;
    char violations[M3_MAX_PARAMETERS][M3_MAX_DETAIL_LEN];
    uint32_t num_checks_performed;
    char checks_performed[M3_MAX_PARAMETERS][M3_MAX_DETAIL_LEN];
    uint8_t authorization_required;
    bool authorization_granted;
} m3_safety_check_result_t;

/* ========================================================================
 * Authorization record (for audit trail)
 * ======================================================================== */

typedef struct {
    char timestamp[M3_MAX_DETAIL_LEN];
    char ecu_id[M3_MAX_ECU_ID_LEN];
    char fault_category[M3_MAX_FAULT_CAT_LEN];
    char parameter[M3_MAX_PARAM_NAME_LEN];
    double old_value;
    double new_value;
    char authorized_by[M3_MAX_AUTH_BYTE_LEN];
    uint8_t authorization_level;
    char asil_class[M3_MAX_AUTH_BYTE_LEN];
    bool safety_checks_passed;
    bool readback_verified;
    bool rollback_performed;
    char post_calibration_status[M3_MAX_AUTH_BYTE_LEN];
} m3_auth_record_t;

/* ========================================================================
 * Audit entry
 * ======================================================================== */

typedef struct {
    char timestamp[M3_MAX_DETAIL_LEN];
    char event_type[M3_MAX_AUTH_BYTE_LEN];  /* SAFETY_CHECK, AUTHORIZE, APPLY, ROLLBACK, MONITOR, ERROR */
    char ecu_id[M3_MAX_ECU_ID_LEN];
    char fault_category[M3_MAX_FAULT_CAT_LEN];
    char parameter[M3_MAX_PARAM_NAME_LEN];
    double old_value;
    double new_value;
    char authorized_by[M3_MAX_AUTH_BYTE_LEN];
    char details[M3_MAX_DETAIL_LEN];
} m3_audit_entry_t;

/* ========================================================================
 * Safety configuration (loaded from ECU-specific JSON or config file)
 * ======================================================================== */

typedef struct {
    char ecu_id[M3_MAX_ECU_ID_LEN];
    uint32_t max_concurrent_changes;
    double max_total_delta_percent;
    uint8_t required_authorization_level;
    uint32_t post_calibration_monitoring_seconds;
    bool rollback_on_monitoring_failure;
    char communication_loss_action[M3_MAX_AUTH_BYTE_LEN];

    /* Parameter constraints */
    struct {
        char parameter[M3_MAX_PARAM_NAME_LEN];
        double min;
        double max;
        double max_delta;
        char asil[M3_MAX_AUTH_BYTE_LEN];
        bool requires_authorization;
        bool readback_required;
        bool used;
    } param_constraints[M3_MAX_PARAMETERS];
    uint32_t num_param_constraints;

    /* Fault constraints */
    struct {
        char fault_category[M3_MAX_FAULT_CAT_LEN];
        uint32_t max_candidates;
        bool require_post_monitoring;
        bool rollback_on_failure;
        bool used;
    } fault_constraints[M3_MAX_PARAMETERS];
    uint32_t num_fault_constraints;
} m3_safety_config_t;

/* ========================================================================
 * Safety gate state
 * ======================================================================== */

typedef struct {
    m3_safety_config_t config;
    m3_audit_entry_t audit_log[M3_MAX_AUDIT_ENTRIES];
    uint32_t num_audit_entries;
    m3_auth_record_t auth_log[M3_MAX_AUTH_LOG_ENTRIES];
    uint32_t num_auth_entries;
    bool initialized;
} m3_safety_gate_t;

/* ========================================================================
 * Public API
 * ======================================================================== */

/* Initialize safety gate with ECU ID and configuration */
void m3_safety_gate_init(
    m3_safety_gate_t *gate,
    const char *ecu_id,
    const m3_safety_config_t *config
);

/* Load safety configuration from a JSON file (path) */
bool m3_safety_gate_load_config(
    m3_safety_gate_t *gate,
    const char *path
);

/* Deterministic package-level safety check (called before any write) */
m3_safety_check_result_t m3_safety_gate_check_package(
    m3_safety_gate_t *gate,
    const calibration_package_t *package,
    const char *authorized_by,
    uint8_t authorization_level
);

/* Deterministic single-write safety check (called before each write) */
m3_safety_check_result_t m3_safety_gate_check_write(
    m3_safety_gate_t *gate,
    const calibration_change_t *change,
    bool authorized,
    bool readback_verified
);

/* Authorize a package (Member 4 authorization step) */
bool m3_safety_gate_authorize(
    m3_safety_gate_t *gate,
    calibration_package_t *package,
    const char *authorized_by,
    uint8_t authorization_level
);

/* Record a completed write in the audit log */
void m3_safety_gate_record_write(
    m3_safety_gate_t *gate,
    const calibration_change_t *change,
    const char *authorized_by,
    bool readback_verified
);

/* Record a rollback in the audit log */
void m3_safety_gate_record_rollback(
    m3_safety_gate_t *gate,
    const calibration_package_t *package,
    const char *authorized_by
);

/* Record post-calibration monitoring result */
void m3_safety_gate_record_monitoring(
    m3_safety_gate_t *gate,
    const calibration_package_t *package,
    bool passed
);

/* Record an error in the audit log */
void m3_safety_gate_record_error(
    m3_safety_gate_t *gate,
    const char *ecu_id,
    const char *fault_category,
    const char *parameter,
    const char *details
);

/* Get audit log entries (returns count) */
uint32_t m3_safety_gate_get_audit_log(
    const m3_safety_gate_t *gate,
    m3_audit_entry_t *out,
    uint32_t max_entries
);

/* Get authorization log entries (returns count) */
uint32_t m3_safety_gate_get_auth_log(
    const m3_safety_gate_t *gate,
    m3_auth_record_t *out,
    uint32_t max_entries
);

/* Save audit log to JSON file */
bool m3_safety_gate_save_audit_log(
    const m3_safety_gate_t *gate,
    const char *path
);

/* Save authorization log to JSON file */
bool m3_safety_gate_save_auth_log(
    const m3_safety_gate_t *gate,
    const char *path
);

#ifdef __cplusplus
}
#endif

#endif /* MEMBER3_SAFETY_GATE_H */
