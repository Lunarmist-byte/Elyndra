#ifndef MEMBER3_CONFIG_H
#define MEMBER3_CONFIG_H

/*
 * Member3 - Automotive Calibration Library (C++ Embedded)
 *
 * Compile-time configuration for embedded deployment.
 * All limits are fixed at compile time to avoid dynamic memory allocation.
 */

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
namespace member3 {
#endif

// Compile-time limits for embedded systems (zero dynamic allocation in hot paths)
constexpr std::size_t MAX_PARAMETER_NAME_LEN  = 64;
constexpr std::size_t MAX_UNIT_LEN            = 16;
constexpr std::size_t MAX_VALIDATION_CRITERIA = 8;
constexpr std::size_t MAX_CHANGES_PER_PACKAGE = 16;
constexpr std::size_t MAX_SAFETY_CHECKS       = 16;
constexpr std::size_t MAX_AUTHORIZATIONS      = 8;
constexpr std::size_t MAX_ECU_ID_LEN          = 64;
constexpr std::size_t MAX_FAULT_CATEGORY_LEN  = 64;
constexpr std::size_t MAX_CHARACTERISTICS     = 32;
constexpr std::size_t MAX_CHAR_NAME_LEN       = 64;
constexpr std::size_t MAX_CANDIDATES_PER_FAULT= 8;
constexpr std::size_t MAX_FAULTS_IN_MAP       = 32;
constexpr std::size_t MAX_HARDWARE_FAULTS     = 16;
constexpr std::size_t MAX_COUPLING_ENTRIES    = 16;
constexpr std::size_t MAX_MODEL_PARAMETERS    = 32;
constexpr std::size_t MAX_AUTH_BYTES          = 32;
constexpr std::size_t MAX_SEED_BYTES          = 16;
constexpr std::size_t MAX_KEY_BYTES           = 16;

// Watchdog timeout in milliseconds
constexpr std::size_t WATCHDOG_TIMEOUT_MS     = 100;

// XCP protocol constants
#ifdef __cplusplus
constexpr uint8_t  XCP_CMD_CONNECT            = 0xFF;
#else
#define XCP_CMD_CONNECT            0xFF
#endif
constexpr uint8_t  XCP_CMD_DISCONNECT         = 0xFE;
constexpr uint8_t  XCP_CMD_GET_STATUS         = 0xFD;
constexpr uint8_t  XCP_CMD_GET_COMM_MODE_INFO = 0xFC;
constexpr uint8_t  XCP_CMD_GET_ID             = 0xF7;
constexpr uint8_t  XCP_CMD_UPLOAD             = 0xF0;
constexpr uint8_t  XCP_CMD_DOWNLOAD           = 0xEF;
constexpr uint8_t  XCP_CMD_SHORT_UPLOAD       = 0xF1;
constexpr uint8_t  XCP_CMD_SHORT_DOWNLOAD     = 0xF2;
constexpr uint8_t  XCP_CMD_SET_CAL_PAGE       = 0xE9;
constexpr uint8_t  XCP_CMD_GET_CAL_PAGE       = 0xE8;
constexpr uint8_t  XCP_CMD_CLEAR_DAQ_LIST     = 0xC7;
constexpr uint8_t  XCP_CMD_ALLOC_DAQ          = 0xC4;
constexpr uint8_t  XCP_CMD_ALLOC_ODT          = 0xC5;
constexpr uint8_t  XCP_CMD_ALLOC_ODT_ENTRY    = 0xC6;
constexpr uint8_t  XCP_CMD_START_STOP_DAQ     = 0xCA;
constexpr uint8_t  XCP_CMD_GET_DAQ_CLOCK      = 0xC0;
constexpr uint8_t  XCP_CMD_UNLOCK             = 0xF6;
constexpr uint8_t  XCP_CMD_SERVICE_REQUEST    = 0xFF;
constexpr uint8_t  XCP_CMD_BUILD_CHECKSUM     = 0xFA;

// XCP error codes
constexpr uint8_t  XCP_OK                     = 0x00;
constexpr uint8_t  XCP_ERR_CMD_BUSY           = 0x10;
constexpr uint8_t  XCP_ERR_CMD_UNKNOWN        = 0x11;
constexpr uint8_t  XCP_ERR_ACCESS_LOCKED      = 0x12;
constexpr uint8_t  XCP_ERR_ACCESS_DENIED      = 0x13;
constexpr uint8_t  XCP_ERR_PAGE_NOT_VALID     = 0x20;

// UDS Security Access
constexpr uint8_t  UDS_SECURITY_ACCESS        = 0x27;
constexpr uint8_t  UDS_SEC_REQUEST_SEED       = 0x01;
constexpr uint8_t  UDS_SEC_SEND_KEY           = 0x02;

// ASIL classes
#ifdef __cplusplus
enum class AsilClass : uint8_t {
    QM   = 0,
    ASIL_A,
    ASIL_B,
    ASIL_C,
    ASIL_D,
    Count
};
#else
typedef enum AsilClass {
    AsilClass_QM   = 0,
    AsilClass_ASIL_A,
    AsilClass_ASIL_B,
    AsilClass_ASIL_C,
    AsilClass_ASIL_D,
    AsilClass_Count
} AsilClass;
#endif

// Package status
#ifdef __cplusplus
enum class PackageStatus : uint8_t {
    Proposed  = 0,
    Approved,
    Rejected,
    Applied,
    RolledBack,
    Count
};
#else
typedef enum PackageStatus {
    PackageStatus_Proposed  = 0,
    PackageStatus_Approved,
    PackageStatus_Rejected,
    PackageStatus_Applied,
    PackageStatus_RolledBack,
    PackageStatus_Count
} PackageStatus;
#endif

// Adjustment types
#ifdef __cplusplus
enum class AdjustmentType : uint8_t {
    Shift    = 0,
    Scale,
    Target,
    Offset,
    Additive,
    Reset,
    Count
};
#else
typedef enum AdjustmentType {
    AdjustmentType_Shift    = 0,
    AdjustmentType_Scale,
    AdjustmentType_Target,
    AdjustmentType_Offset,
    AdjustmentType_Additive,
    AdjustmentType_Reset,
    AdjustmentType_Count
} AdjustmentType;
#endif

// Error codes (embedded: no exceptions)
#ifdef __cplusplus
enum class M3Error : uint8_t {
#else
typedef enum M3Error {
#endif
    None                = 0,
    NotConnected        = 1,
    NotAuthorized       = 2,
    NotCalibrationEcu   = 3,
    OutOfBounds         = 4,
    InvalidParameter    = 5,
    TransportFailure    = 6,
    Timeout             = 7,
    ChecksumMismatch    = 8,
    BufferFull          = 9,
    WatchdogExpired     = 10,
    InvalidState        = 11,
    MemoryFull          = 12,
#ifdef __cplusplus
};
#else
} M3Error;
#endif

// Watchdog interface (to be implemented by platform)
#ifdef __cplusplus
class Watchdog {
public:
    virtual ~Watchdog() = default;
    virtual void kick() noexcept = 0;
    virtual bool expired() const noexcept = 0;
};

// Null watchdog (for platforms without hardware watchdog)
class NullWatchdog : public Watchdog {
public:
    void kick() noexcept override {}
    bool expired() const noexcept override { return false; }
};
#endif

#ifdef __cplusplus
} // namespace member3
#endif

#endif /* MEMBER3_CONFIG_H */
