#include "presonus/uc/ParamElement.hpp"
#include "presonus/uc/ParamListElement.hpp"
#include "presonus/uc/RootElement.hpp"
#include <cmath>
#include <cstdio>
namespace Presonus::UC {
const Core::EnumInfo ParamElement::typeEnum[] = {
    {"toggle", 0}, {"int", 1},   {"list", 2},  {"float", 3},
    {"string", 4}, {"alias", 5}, {"color", 6}, {nullptr, 0}};
const Core::EnumInfo ParamElement::flagsEnum[] = {
    {"bipolar", 1},  {"storable", 2}, {"private", 4},
    {"linkable", 8}, {"mutable", 16}, {"readonly", 32},
    {"user1", 64},   {"user2", 128},  {nullptr, 0}};
ParamElement::ParamElement(const MetaElement &m) : ParamRangeElement(m) {}
ParamElement::~ParamElement() = default;
bool ParamElement::load(const ElementAttributes &a) {
  name_ = a.lookupName("name");
  short_ = a.lookupName("short");
  type_ = Core::EnumInfo::parseOne(Core::ConstString(a.lookupName("type")),
                                   typeEnum, 0);
  range_ = a.lookupName("range");
  classname_ = a.lookupName("classname");
  ParamRangeElement::load(a);
  if (type_ == 1) {
    // Actual inherited range storage; native floors min/max/default, not
    // midpoint.
    auto &r = const_cast<ParamRange &>(range());
    r.minimum = std::floor(r.minimum);
    r.maximum = std::floor(r.maximum);
    r.defaultValue = std::floor(r.defaultValue);
  }
  flags_ = Core::EnumInfo::parseMultiple(
      Core::ConstString(a.lookupName("flags")), flagsEnum);
  long long tag = 0;
  const char *text = a.lookupName("tag");
  if (std::sscanf(text ? text : "", "%lld", &tag) == 1) {
    flags_ |= 0x100;
    tag_ = static_cast<int>(tag);
  }
  return true;
}
bool ParamElement::save(ElementAttributes &a) const {
  Core::CString128 type, flags;
  Core::EnumInfo::printOne(type, type_, typeEnum);
  Core::EnumInfo::printMultiple(flags, flags_, flagsEnum);
  a.storeName("name", name_.str());
  a.storeName("type", type.str());
  a.storeName("flags", flags.str());
  a.storeName("range", range_.str());
  a.storeName("classname", classname_.str());
  return ParamRangeElement::save(a);
}
void ParamElement::setTag(int tag) {
  tag_ = tag;
  flags_ |= 0x100;
}
ParamListElement *ParamElement::getParamList() const {
  auto *parent = presonus::uc::ElementAccess::parent(*this);
  return parent && parent->isElementClass("uc:ParamList")
             ? static_cast<ParamListElement *>(const_cast<Element *>(parent))
             : nullptr;
}
int ParamElement::getTag() const {
  if (flags_ & 0x100)
    return tag_;
  auto *list = getParamList();
  return list ? list->startTag() + list->getIndex(this) : -1;
}
void ParamElement::getRange(ParamRange &output) const {
  auto *root = getRoot();
  auto *base =
      root && !range_.isEmpty()
          ? static_cast<RootElement *>(root)->findParamRange(range_.str())
          : nullptr;
  if (!base) {
    output = range();
    return;
  }
  output = base->range();
  const auto &local = range();
  auto mask = presence();
  if (mask & 1)
    output.minimum = local.minimum;
  if (mask & 2)
    output.maximum = local.maximum;
  if (mask & 4)
    output.midpoint = local.midpoint;
  if (mask & 8)
    output.defaultValue = local.defaultValue;
  if (mask & 16)
    output.steps = local.steps;
  if (!local.units.isEmpty())
    output.units = local.units;
  // Native copies a nonempty curve into units too: preserve the observed
  // behavior.
  if (!local.curve.isEmpty())
    output.units = local.curve;
}
} // namespace Presonus::UC
