#include "presonus/uc/FallbackElement.hpp"
#include "presonus/uc/IncludeElement.hpp"
namespace Presonus::UC {
FallbackElement::FallbackElement(const MetaElement &m) : Element(m) {}
FallbackElement::~FallbackElement() = default;
IncludeElement *FallbackElement::getFirstIncludeElement() const {
  using A = presonus::uc::ElementAccess;
  if (!A::childCount(*this))
    return nullptr;
  auto *first = A::childAt(*this, 0);
  return first && first->isElementClass("xi:include")
             ? static_cast<IncludeElement *>(first)
             : nullptr;
}
} // namespace Presonus::UC
