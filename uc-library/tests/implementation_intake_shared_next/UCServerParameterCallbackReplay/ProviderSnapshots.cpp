#include "SnapshotInput.hpp"
#include <bit>
#include <cassert>
#include <cstring>
using namespace Core::Portable;
namespace {
struct NumericSnapshot : NumericParam {
  const SnapshotInput &input;
  Core::FloatFormatter formatter;
  NumericSnapshot(const ParamInfo &info, const SnapshotInput &input)
      : NumericParam(info), input(input), formatter(input.formatter.c_str()) {
    if (!input.formatter.empty())
      setFormatter(&formatter);
  }
  float getNormalized() const override {
    return std::bit_cast<float>(input.value);
  }
  float getMin() const override { return std::bit_cast<float>(input.min); }
  float getMax() const override { return std::bit_cast<float>(input.max); }
  float getDefault() const override {
    return std::bit_cast<float>(input.defaultValue);
  }
};
struct ListSnapshot : ListParam {
  const SnapshotInput &input;
  std::vector<const char *> pointers;
  ListSnapshot(const ParamInfo &info, const SnapshotInput &input)
      : ListParam(info), input(input) {
    for (std::size_t i = 0; i < input.strings.size(); ++i)
      pointers.push_back(input.nullStrings[i] ? nullptr
                                              : input.strings[i].c_str());
    setSharedStrings(pointers.data(), static_cast<int>(pointers.size()));
  }
  float getNormalized() const override {
    return std::bit_cast<float>(input.value);
  }
};
struct SnapshotComponent : Presonus::UC::ServerComponent {
  SnapshotComponent() : ServerComponent("") {}
  void adopt(Parameter *p) { paramList.add(p); }
};
} // namespace
std::unique_ptr<Parameter> makeSnapshot(const SnapshotInput &input,
                                        ParamInfo &info) {
  assert(input.path.size() < sizeof(info.name));
  info = {};
  info.tag = 71;
  std::memcpy(info.name, input.path.c_str(), input.path.size() + 1);
  info.flags = input.publicParameter ? 0 : ParamInfo::kPrivate;
  info.type = input.kind == "string"  ? ParamInfo::kString
              : input.kind == "color" ? ParamInfo::kColor
              : input.kind == "list"  ? ParamInfo::kList
                                      : ParamInfo::kFloat;
  info.minValue = std::bit_cast<float>(input.min);
  info.maxValue = std::bit_cast<float>(input.max);
  info.defaultValue = std::bit_cast<float>(input.defaultValue);
  info.midValue = std::bit_cast<float>(input.mid);
  std::unique_ptr<Parameter> p;
  if (input.kind == "string") {
    auto s = std::make_unique<StringParam>(info);
    s->fromString(input.text.c_str(), false);
    p = std::move(s);
  } else if (input.kind == "color") {
    auto c = std::make_unique<ColorParam>(info);
    c->setColor(0x1234abcd, false);
    p = std::move(c);
  } else if (input.kind == "list")
    p = std::make_unique<ListSnapshot>(info, input);
  else {
    auto n = std::make_unique<NumericSnapshot>(info, input);
    if (!input.interpolator.empty()) {
      auto *i = new Core::LinearInterpolator;
      i->setName(input.interpolator.c_str());
      i->setRange(info.minValue, info.maxValue, info.midValue);
      n->setInterpolator(i);
    }
    p = std::move(n);
  }
  p->enable(input.enabled);
  return p;
}
std::unique_ptr<Presonus::UC::ServerComponent>
makeSnapshotComponent(Parameter *p) {
  auto c = std::make_unique<SnapshotComponent>();
  c->adopt(p);
  return c;
}
