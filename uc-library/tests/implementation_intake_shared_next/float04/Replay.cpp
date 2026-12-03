#include "core/portable/coreparams.h"
#include "presonus/mixer/MixerComponentBase.hpp"
#include <cassert>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <iostream>
using namespace Core::Portable;
struct RawParameter final : NumericParam {
  float raw;
  RawParameter(const ParamInfo &info, std::uint32_t bits) : NumericParam(info) {
    std::memcpy(&raw, &bits, sizeof(raw));
  }
  ParamValue getValue() const override { return raw; }
};
struct Parameters : Component {
  void add(Parameter *p) { paramList.add(p); }
};
int main(int argc, char **argv) {
  assert(argc == 2);
  const auto bits =
      static_cast<std::uint32_t>(std::strtoul(argv[1], nullptr, 10));
  const ParamInfo info =
      PARAM_FLOAT(5, "cascade", 0, 3, 0, 1, nullptr, nullptr, 0, 0);
  Parameters parameters;
  parameters.add(new RawParameter(info, bits));
  Presonus::Mixer::MixerComponentBase mixer;
  mixer.cascadeParameters = &parameters;
  std::cout << (mixer.isSlave() ? 1 : 0) << '\n';
}
