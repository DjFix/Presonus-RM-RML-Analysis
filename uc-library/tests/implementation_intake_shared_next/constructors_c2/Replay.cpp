#include "presonus/DspComponent.hpp"
#include "presonus/dsp/SLReverbController.hpp"
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>

// Language-level base initialization emits the exact C2 call, not a C1-only
// complete-object call. These probes are independent test construction types.
struct ReverbProbe final : Presonus::Dsp::SLReverbController {
  explicit ReverbProbe(int id) : SLReverbController(id) {}
};
struct DspProbe final : Presonus::DspComponent {
  DspProbe(const char *name, Presonus::Dsp::IController *controller)
      : DspComponent(name, controller) {}
};
static void store(std::array<std::byte, 1024> &memory, unsigned offset,
                  std::uint32_t value) {
  std::memcpy(memory.data() + offset, &value, sizeof(value));
}
int main(int argc, char **argv) {
  assert(argc >= 3);
  if (std::string(argv[1]) == "reverb") {
    const int id = std::stoi(argv[2]);
    ReverbProbe probe(id);
    const auto &s = probe.sourceState();
    assert(s.constructorId == id && s.descriptorList == nullptr);
    assert(s.handler == nullptr && s.target == nullptr);
    assert(probe.reverbBiquad() != nullptr);
    const auto &provider = probe.reverbBiquad()->portableState();
    assert(provider.mode == 6 && provider.word54 == 1);
    auto memory = probe.reverbSourceState().memory;
    store(memory, 4, s.word04);
    store(memory, 8, s.word08);
    store(memory, 12, s.descriptorList ? 1U : 0U);
    store(memory, 16, s.word10);
    store(memory, 20, s.word14);
    store(memory, 24, static_cast<std::uint32_t>(s.constructorId));
    memory[28] = std::byte{s.processDirty};
    memory[29] = std::byte{s.byte1d};
    store(memory, 32, s.word20);
    store(memory, 36, s.processRateBits);
    // This is a semantic projection. The original vptr and untouched storage
    // do not acquire a host layout or equality claim.
    for (auto byte : memory)
      std::printf("%02x", std::to_integer<unsigned>(byte));
    std::puts("");
    return 0;
  }
  assert(std::string(argv[1]) == "dsp" && argc == 4);
  const unsigned length = static_cast<unsigned>(std::stoul(argv[2]));
  const bool present = std::stoi(argv[3]) != 0;
  const std::string name(length, 'n');
  ReverbProbe realController(77);
  auto *controller = present ? &realController : nullptr;
  DspProbe probe(name.c_str(), controller);
  const auto &s = probe.lifecycleState();
  assert(probe.getController() == controller);
  // These are actual pinned CCL provider observations, independent of the
  // native opaque provider boundaries and original ARM object layout.
  assert(std::string(probe.coreComponent().getName().str()) ==
         name.substr(0, 31));
  assert(probe.linkAttributes().countAttributes() == 0);
  std::printf("%u %u %u %u %u %u %u %u\n", unsigned(s.serverFlag),
              unsigned(s.baseFlag), unsigned(s.targetedFlag), unsigned(s.slave),
              unsigned(s.enabled), unsigned(s.partner != nullptr),
              unsigned(probe.getController() != nullptr), probe.readoutCount());
}
