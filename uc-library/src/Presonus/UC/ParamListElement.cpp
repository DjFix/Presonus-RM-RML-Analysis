#include "presonus/uc/ParamListElement.hpp"
#include "presonus/uc/RootElement.hpp"
#include <cstdio>
namespace Presonus::UC {
ParamListElement::ParamListElement(const MetaElement &m) : Element(m) {}
ParamListElement::~ParamListElement() = default;
bool ParamListElement::load(const ElementAttributes &a) {
  inherit_ = a.lookupName("inherit");
  mixin_ = a.lookupName("mixin");
  long long value = 0;
  auto *text = a.lookupName("starttag");
  std::sscanf(text ? text : "", "%lld", &value);
  starttag_ = static_cast<int>(value);
  return Element::load(a);
}
bool ParamListElement::save(ElementAttributes &a) const {
  a.storeName("inherit", inherit_.str());
  a.storeName("mixin", mixin_.str());
  Core::CString32 tag;
  tag.appendFormat("%d", starttag_);
  a.storeName("starttag", tag.str());
  return Element::save(a);
}
int ParamListElement::getParamCount() const {
  return presonus::uc::ElementAccess::childCount(*this);
}
Core::CString64 ParamListElement::getTopLevelListName() const {
  Core::CString64 result;
  if (!inherit_.isEmpty()) {
    if (auto *root = getRoot()) {
      Core::Vector<ParamListElement *> lists;
      static_cast<RootElement *>(root)->getInheritedParamLists(lists,
                                                               inherit_.str());
      if (!lists.isEmpty())
        result = presonus::uc::ElementAccess::name(*lists.at(0));
    }
    if (result.isEmpty())
      result = inherit_;
  }
  if (result.isEmpty())
    result = presonus::uc::ElementAccess::name(*this);
  return result;
}
} // namespace Presonus::UC
