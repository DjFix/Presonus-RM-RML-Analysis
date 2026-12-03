#include "presonus/mixer/ParamLink.hpp"
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
extern "C" void
callback(Presonus::Mixer::ParamLink *, Core::Portable::Parameter *, int) asm(
    "_ZN8Presonus5Mixer9ParamLink12paramChangedEPN4Core8Portable9ParameterEi");
static std::uint32_t bits(float v) {
  std::uint32_t result;
  std::memcpy(&result, &v, 4);
  return result;
}
int main(int argc, char **argv) {
  if (argc == 1) {
    Core::Portable::ParamInfo info{};
    info.type = Core::Portable::ParamInfo::kFloat;
    info.maxValue = 1.f;
    for (unsigned order = 0; order < 3; ++order) {
      auto *a = new Core::Portable::NumericParam(info);
      auto *b = order == 2 ? a : new Core::Portable::NumericParam(info);
      auto *link = new Presonus::Mixer::ParamLink(a, "lifetime", true);
      link->portableSetTarget(b);
      if (b != a)
        b->addObserver(link);
      if (order == 1) {
        delete b;
        assert(link->portableTarget() == nullptr);
        delete link;
        delete a;
      } else {
        delete a;
        if (b == a)
          assert(link->portableTarget() == nullptr);
        // No callback/forwarding after primary death: parameter() is borrowed.
        delete link;
        if (b != a)
          delete b;
      }
    }
    return 0;
  }

  if (argc != 5)
    return 2;
  int present = std::atoi(argv[1]), mode = std::atoi(argv[2]),
      event = std::atoi(argv[3]), reason = std::atoi(argv[4]);
  Core::Portable::ParamInfo info{};
  info.type = Core::Portable::ParamInfo::kFloat;
  info.maxValue = 1.f;
  Core::Portable::NumericParam a(info), b(info), other(info);
  a.setValue(0.25f);
  b.setValue(0.75f);
  other.setValue(0.5f);
  auto *primary = present ? &a : nullptr;
  auto *target = mode == 0 ? nullptr : mode == 2 ? primary : &b;
  Core::Portable::Parameter *arg = event == 0   ? (primary ? primary : &other)
                                   : event == 1 ? (target ? target : &other)
                                                : &other;
  Presonus::Mixer::ParamLink link(primary, "numeric", true);
  link.portableSetTarget(target);
  callback(&link, arg, reason);
  std::printf("%u %u %u\n", bits(a.getValue()), bits(b.getValue()),
              unsigned(link.portableTarget() != nullptr));
}
