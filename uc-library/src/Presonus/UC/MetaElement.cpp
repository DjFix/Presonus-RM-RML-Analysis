#include "presonus/uc/element.hpp"
#include "presonus/uc/meta_element.hpp"

#include <cstring>

namespace Presonus::UC {

bool MetaElement::isClass(const char *className) const {
  return std::strcmp(className_ ? className_ : "",
                     className ? className : "") == 0;
}

const MetaElement &MetaElement::Unknown() {
  static const MetaElement unknownMetaElement("",
                                              &Element::createElement<Element>);
  return unknownMetaElement;
}
} // namespace Presonus::UC
