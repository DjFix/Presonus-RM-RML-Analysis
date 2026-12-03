#include "presonus/uc/ForEachParamStatement.hpp"
#include "presonus/uc/ParamElement.hpp"
namespace Presonus::UC {
ForEachParamStatement::ForEachParamStatement(const MetaElement &m)
    : Element(m) {}
ForEachParamStatement::~ForEachParamStatement() = default;
bool ForEachParamStatement::load(const ElementAttributes &a) {
  component_ = a.lookupName("component");
  name_ = a.lookupName("name");
  flags_ = Core::EnumInfo::parseMultiple(
      Core::ConstString(a.lookupName("flags")), ParamElement::flagsEnum);
  return Element::load(a);
}
bool ForEachParamStatement::save(ElementAttributes &a) const {
  a.storeName("component", component_.str());
  a.storeName("name", name_.str());
  Core::CString128 flags;
  Core::EnumInfo::printMultiple(flags, flags_, ParamElement::flagsEnum);
  a.storeName("flags", flags.str());
  return Element::save(a);
}
} // namespace Presonus::UC
