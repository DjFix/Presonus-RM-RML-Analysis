#include "presonus/surface/SLMappingState.hpp"
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <iostream>
int main(int argc, char **argv) {
  if (argc != 2)
    return 2;
  std::uint32_t bits = std::strtoul(argv[1], nullptr, 10);
  float value;
  std::memcpy(&value, &bits, 4);
  Core::Portable::ParamInfo info{};
  info.type = Core::Portable::ParamInfo::kFloat;
  info.tag = 1000;
  info.minValue = -2147483648.f;
  info.maxValue = 2147483520.f;
  Presonus::Surface::EQPageComponent page;
  auto *parameter = new Core::Portable::NumericParam(info);
  presonus::surface::PageObserverAccess::encoderParameters(page).add(parameter);
  parameter->setValue(value, false);
  if (parameter->getValue() != value)
    return 3;
  std::cout << page.getEqEncoderMode() << '\n';
}
