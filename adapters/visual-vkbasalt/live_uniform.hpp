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
    using Snapshot = std::array<std::array<float, 4>, 12>;
    size_t slot;
    static const Snapshot& snapshot() {
        using Clock = std::chrono::steady_clock;
        static thread_local Snapshot values{};
        static thread_local Clock::time_point next{};
        const auto now = Clock::now();
        if (now >= next) {
            next = now + std::chrono::milliseconds(50);
            static const std::string path = [] {
                if (const char* path = std::getenv("VISIONDECK_UNIFORMS")) return std::string(path);
                if (const char* dir = std::getenv("XDG_CONFIG_HOME")) return std::string(dir) + "/vkBasalt/visiondeck.bin";
                const char* home = std::getenv("HOME");
                return std::string(home ? home : "") + "/.config/vkBasalt/visiondeck.bin";
            }();
            Snapshot incoming{};
            std::ifstream input(path, std::ios::binary);
            if (input.read(reinterpret_cast<char*>(incoming.data()), sizeof(incoming))) values = incoming;
        }
        return values;
    }
public:
    explicit VisionDeckUniform(const reshadefx::uniform_info& info) : slot(12) {
        offset = info.offset;
        for (const auto& attr : info.annotations)
            if (attr.name == "slot") slot = attr.value.as_uint[0];
    }
    void update(void* buffer) override {
        if (slot < 12) std::memcpy(static_cast<unsigned char*>(buffer) + offset, snapshot()[slot].data(), 16);
    }
};
} // namespace vkBasalt
