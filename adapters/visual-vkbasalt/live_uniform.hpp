// VisionDeck extension for vkBasalt. Each file replacement is one complete snapshot.
#pragma once
#include <array>
#include <chrono>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <string>

namespace vkBasalt {
class VisionDeckUniform final : public ReshadeUniform {
    static constexpr std::streamsize legacy_size = 12 * 4 * sizeof(float);
    static constexpr size_t slots = 37;
    using Snapshot = std::array<std::array<float, 4>, slots>;
    size_t slot;

    static Snapshot& snapshot() {
        static Snapshot values{};
        return values;
    }

public:
    // Called under vkBasalt's present lock before any effect reads its uniforms.
    static void refresh() {
        using Clock = std::chrono::steady_clock;
        static Clock::time_point next{};
        const auto now = Clock::now();
        if (now < next) return;
        next = now + std::chrono::milliseconds(50);
        static const std::string path = [] {
            if (const char* path = std::getenv("VISIONDECK_UNIFORMS")) return std::string(path);
            if (const char* dir = std::getenv("XDG_CONFIG_HOME")) return std::string(dir) + "/vkBasalt/visiondeck.bin";
            const char* home = std::getenv("HOME");
            return std::string(home ? home : "") + "/.config/vkBasalt/visiondeck.bin";
        }();
        Snapshot incoming{};
        std::ifstream input(path, std::ios::binary);
        input.read(reinterpret_cast<char*>(incoming.data()), sizeof(incoming));
        if (input.gcount() == sizeof(incoming) || input.gcount() == legacy_size) snapshot() = incoming;
    }

    explicit VisionDeckUniform(const reshadefx::uniform_info& info) : slot(slots) {
        offset = info.offset;
        for (const auto& attr : info.annotations)
            if (attr.name == "slot") slot = attr.value.as_uint[0];
    }
    void update(void* buffer) override {
        if (slot < slots) std::memcpy(static_cast<unsigned char*>(buffer) + offset, snapshot()[slot].data(), 16);
    }
};
} // namespace vkBasalt
