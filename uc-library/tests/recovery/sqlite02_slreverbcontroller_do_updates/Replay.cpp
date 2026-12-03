#include "presonus/dsp/SLReverbController.hpp"
#include <cstddef>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <string>

namespace {
void printBytes(const std::byte *start, std::size_t length) {
  for (std::size_t i = 0; i < length; ++i)
    std::cout << std::hex << std::setfill('0') << std::setw(2)
              << std::to_integer<unsigned>(start[i]);
  std::cout << '\n';
}

class Target final : public Core::IPropertyHandler {
public:
  explicit Target(const presonus::dsp::ReverbPortState &state)
      : state_(state) {}

  void setProperty(const Core::Property &property) override {
    if (property.size != 0x1f0 && property.size != 0xd0)
      std::abort();
    printBytes(reinterpret_cast<const std::byte *>(&property), property.size);
    printBytes(state_.memory.data(), state_.memory.size());
  }
  void getProperty(Core::Property &) override { std::abort(); }
  void release() override { std::abort(); }

private:
  const presonus::dsp::ReverbPortState &state_;
};
} // namespace

int main(int argc, char **argv) {
  if (argc != 6)
    return 2;
  const std::string initial(argv[1]);
  presonus::dsp::ReverbPortState borrowed;
  Presonus::Dsp::SLReverbController borrowedController(borrowed);
  Presonus::Dsp::SLReverbController ownedController(3);
  auto &reverb =
      std::string(argv[5]) == "owned" ? ownedController : borrowedController;
  auto &state = reverb.reverbSourceState();
  if (initial.size() != 2 * state.memory.size())
    return 3;
  for (std::size_t i = 0; i < state.memory.size(); ++i)
    state.memory[i] = static_cast<std::byte>(
        std::stoul(initial.substr(2 * i, 2), nullptr, 16));
  reverb.sourceState().word04 = static_cast<unsigned>(std::stoul(argv[2]));
  Target target(state);
  if (std::string(argv[3]) == "target")
    reverb.setTarget(&target);
  Presonus::Dsp::Controller &controller = reverb;
  auto volatile update = &Presonus::Dsp::Controller::doUpdates;
  for (int call = 0; call < std::stoi(argv[4]); ++call)
    (controller.*update)();
  reverb.setTarget(nullptr);
  printBytes(state.memory.data(), state.memory.size());
}
