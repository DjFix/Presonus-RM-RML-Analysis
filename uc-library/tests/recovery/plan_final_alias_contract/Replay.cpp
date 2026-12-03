#include "core/portable/coreparams.h"
#include "presonus/mixer/AliasMapping.hpp"
#include <cassert>
#include <cstring>
#include <string>
extern "C" void
aliasC1(void *, Core::Portable::AliasParam *, Core::Portable::Parameter *,
        const char *) asm("_ZN8Presonus5Mixer12AliasMappingC1EPN4Core8Portable1"
                          "0AliasParamEPNS3_9ParameterEPKc");
int main() {
  Core::Portable::ParamInfo info{};
  info.type = Core::Portable::ParamInfo::kFloat;
  info.maxValue = 1.f;
  Core::Portable::NumericParam parameter(info);
  Core::Portable::AliasParam alias(info);
  unsigned cases = 0;
  for (unsigned length : {0U, 1U, 30U, 31U, 32U, 64U}) {
    const std::string name(length, 'x');
    for (bool nullAlias : {false, true})
      for (bool nullParameter : {false, true}) {
        alignas(Presonus::Mixer::AliasMapping) unsigned char
            storage[sizeof(Presonus::Mixer::AliasMapping)];
        auto *a = reinterpret_cast<Presonus::Mixer::AliasMapping *>(storage);
        aliasC1(a, nullAlias ? nullptr : &alias,
                nullParameter ? nullptr : &parameter, name.c_str());
        assert(a->alias() == (nullAlias ? nullptr : &alias));
        assert(a->parameter() == (nullParameter ? nullptr : &parameter));
        assert(std::string(a->name()) == name.substr(0, 31));
        a->~AliasMapping();
        parameter.setValue(0.5f, false);
        assert(parameter.getValue() == 0.5f);
        ++cases;
      }
  }
  return cases == 24 ? 0 : 1;
}
