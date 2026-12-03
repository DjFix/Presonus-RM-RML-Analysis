#include "presonus/uc/IncludeElement.hpp"
#include "presonus/uc/FallbackElement.hpp"
namespace Presonus::UC {
IncludeElement::IncludeElement(const MetaElement &m) : Element(m) {}
IncludeElement::~IncludeElement() = default;
bool IncludeElement::load(const ElementAttributes &a) {
  href_ = a.lookupName("href");
  return Element::load(a);
}
bool IncludeElement::save(ElementAttributes &a) const {
  a.storeName("href", href_.str());
  return Element::save(a);
}
IncludeElement *IncludeElement::getFallbackInclude() const {
  using A = presonus::uc::ElementAccess;
  if (!A::childCount(*this))
    return nullptr;
  auto *first = A::childAt(*this, 0);
  if (!first || !first->isElementClass("xi:fallback"))
    return nullptr;
  return static_cast<FallbackElement *>(first)->getFirstIncludeElement();
}
} // namespace Presonus::UC
