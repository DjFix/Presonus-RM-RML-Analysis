#include "presonus/mixer/FilterGroupManager.hpp"
#include <cassert>
#include <cstring>
#include <string>
struct Probe final : Presonus::Mixer::FilterGroupManager {
  explicit Probe(const char *name) : FilterGroupManager(name) {}
  bool feedback() const { return paramList.isFeedbackNeeded(); }
  unsigned changes = 0;
  void paramChanged(Core::Portable::Parameter *, int message) override {
    if (message == Core::Portable::Parameter::kChanged)
      ++changes;
  }
};
int main() {
  for (unsigned length : {0U, 1U, 31U, 64U}) {
    const std::string name(length, 'n');
    Probe p(name.c_str());
    assert(p.feedback());
    assert(std::string(p.getName().str()) == name.substr(0, 31));
    Core::Portable::ParamInfo info{};
    info.type = Core::Portable::ParamInfo::kFloat;
    info.tag = 7;
    std::strcpy(info.name, "value");
    info.maxValue = 1.f;
    p.addParameters(&info, 1);
    p.getParameterByTag(7)->setValue(0.5f, true);
    assert(p.changes == 1);
  }
}
