#ifndef MEMBER3_TRANSPORT_H
#define MEMBER3_TRANSPORT_H

#include "config.h"

#include <cstdint>
#include <cstring>
#include <string>

namespace member3 {

/*
 * Transport - protocol-agnostic ECU bus abstraction.
 * Embedded implementations must override connect/read/write.
 * All operations are blocking with timeout; no dynamic allocation.
 */
class Transport {
public:
    virtual ~Transport() = default;

    [[nodiscard]] virtual M3Error connect(int timeout_ms = 5000) = 0;
    virtual void disconnect() noexcept = 0;
    [[nodiscard]] virtual bool is_connected() const noexcept = 0;

    [[nodiscard]] virtual M3Error read_raw(
        uint32_t address,
        uint8_t* data,
        size_t size,
        int timeout_ms = 5000) = 0;

    [[nodiscard]] virtual M3Error write_raw(
        uint32_t address,
        const uint8_t* data,
        size_t size,
        int timeout_ms = 5000) = 0;

    [[nodiscard]] virtual bool supports_calibration() const noexcept = 0;
    [[nodiscard]] virtual const char* error() const noexcept = 0;
    [[nodiscard]] virtual const char* channel() const noexcept = 0;
};

// CRC-16/CCITT-FALSE (used by XCP checksum and UDS)
[[nodiscard]] inline uint16_t crc16_ccitt(
    const uint8_t* data, size_t len, uint16_t init = 0xFFFF) noexcept {
    uint16_t crc = init;
    for (size_t i = 0; i < len; ++i) {
        crc ^= static_cast<uint16_t>(data[i]) << 8;
        for (int b = 0; b < 8; ++b) {
            if (crc & 0x8000u) crc = (crc << 1) ^ 0x1021u;
            else crc <<= 1;
        }
    }
    return crc;
}

/*
 * VirtualTransport - in-memory ECU simulation for embedded testing.
 * Zero dependencies, suitable for unit testing on target.
 */
class VirtualTransport : public Transport {
public:
    explicit VirtualTransport(const char* channel = "virtual",
                              bool supports_calibration = false)
        : supports_calibration_(supports_calibration) {
        std::strncpy(channel_, channel, sizeof(channel_) - 1);
        channel_[sizeof(channel_) - 1] = '\0';
        for (auto& e : entries_) e.used = false;
    }

    [[nodiscard]] M3Error connect(int timeout_ms = 5000) noexcept override {
        (void)timeout_ms;
        connected_ = true;
        return M3Error::None;
    }

    void disconnect() noexcept override { connected_ = false; }

    [[nodiscard]] bool is_connected() const noexcept override {
        return connected_;
    }

    [[nodiscard]] M3Error read_raw(
        uint32_t address, uint8_t* data, size_t size,
        int timeout_ms = 5000) noexcept override {
        (void)timeout_ms;
        if (!connected_) return M3Error::NotConnected;
        for (auto& e : entries_) {
            if (e.used && e.address == address) {
                size_t copy_size = (size < e.size) ? size : e.size;
                std::memcpy(data, e.data, copy_size);
                if (copy_size < size)
                    std::memset(data + copy_size, 0, size - copy_size);
                return M3Error::None;
            }
        }
        std::memset(data, 0, size);
        return M3Error::None;
    }

    [[nodiscard]] M3Error write_raw(
        uint32_t address, const uint8_t* data, size_t size,
        int timeout_ms = 5000) noexcept override {
        (void)timeout_ms;
        if (!connected_ || !supports_calibration_)
            return M3Error::NotAuthorized;
        if (size > 8) return M3Error::InvalidParameter;
        for (auto& e : entries_) {
            if (!e.used) {
                e.address = address;
                e.size = size;
                std::memcpy(e.data, data, size);
                e.used = true;
                return M3Error::None;
            }
            if (e.used && e.address == address) {
                e.size = size;
                std::memcpy(e.data, data, size);
                return M3Error::None;
            }
        }
        return M3Error::MemoryFull;
    }

    void set_memory(uint32_t address, const uint8_t* data, size_t size) {
        if (size > 8) return;
        for (auto& e : entries_) {
            if (!e.used) {
                e.address = address;
                e.size = size;
                std::memcpy(e.data, data, size);
                e.used = true;
                return;
            }
            if (e.used && e.address == address) {
                e.size = size;
                std::memcpy(e.data, data, size);
                return;
            }
        }
    }

    [[nodiscard]] bool supports_calibration() const noexcept override {
        return supports_calibration_;
    }

    [[nodiscard]] const char* error() const noexcept override { return error_; }
    [[nodiscard]] const char* channel() const noexcept override { return channel_; }

    void set_supports_calibration(bool v) noexcept { supports_calibration_ = v; }
    void set_error(const char* e) noexcept {
        std::strncpy(error_, e, sizeof(error_) - 1);
        error_[sizeof(error_) - 1] = '\0';
    }

private:
    char channel_[64] = {};
    bool connected_ = false;
    bool supports_calibration_ = false;
    char error_[128] = {};
    struct MemEntry {
        uint32_t address = 0;
        uint8_t data[8] = {};
        size_t size = 0;
        bool used = false;
    };
    MemEntry entries_[64] = {};
};

// SocketCAN transport (Linux only) - read-only CAN observation
#if defined(__linux__)
#include <linux/can.h>
#include <linux/can/raw.h>
#include <net/if.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <unistd.h>

class SocketCanTransport : public Transport {
public:
    explicit SocketCanTransport(const char* channel = "can0") {
        std::strncpy(channel_, channel, sizeof(channel_) - 1);
        channel_[sizeof(channel_) - 1] = '\0';
        fd_ = -1;
    }

    ~SocketCanTransport() { disconnect(); }

    [[nodiscard]] M3Error connect(int timeout_ms = 5000) noexcept override {
        (void)timeout_ms;
        fd_ = socket(PF_CAN, SOCK_RAW, CAN_RAW);
        if (fd_ < 0) return M3Error::TransportFailure;

        struct ifreq ifr{};
        std::strncpy(ifr.ifr_name, channel_, IFNAMSIZ - 1);
        if (ioctl(fd_, SIOCGIFINDEX, &ifr) < 0) {
            close(fd_); fd_ = -1;
            return M3Error::TransportFailure;
        }

        struct sockaddr_can addr{};
        addr.can_family = AF_CAN;
        addr.can_ifindex = ifr.ifr_ifindex;
        if (bind(fd_, reinterpret_cast<struct sockaddr*>(&addr),
                 sizeof(addr)) < 0) {
            close(fd_); fd_ = -1;
            return M3Error::TransportFailure;
        }
        connected_ = true;
        return M3Error::None;
    }

    void disconnect() noexcept override {
        if (fd_ >= 0) { close(fd_); fd_ = -1; }
        connected_ = false;
    }

    [[nodiscard]] bool is_connected() const noexcept override {
        return connected_;
    }

    [[nodiscard]] M3Error read_raw(
        uint32_t, uint8_t*, size_t, int timeout_ms = 5000) noexcept override {
        (void)timeout_ms;
        return M3Error::None; // Read-only discovery
    }

    [[nodiscard]] M3Error write_raw(
        uint32_t, const uint8_t*, size_t, int timeout_ms = 5000) noexcept override {
        (void)timeout_ms;
        return M3Error::None; // Never write on raw CAN
    }

    [[nodiscard]] bool supports_calibration() const noexcept override {
        return false;
    }

    [[nodiscard]] const char* error() const noexcept override { return error_; }
    [[nodiscard]] const char* channel() const noexcept override { return channel_; }

private:
    char channel_[64] = {};
    int fd_;
    bool connected_ = false;
    char error_[128] = {};
};
#endif // defined(__linux__)

} // namespace member3

#endif // MEMBER3_TRANSPORT_H
