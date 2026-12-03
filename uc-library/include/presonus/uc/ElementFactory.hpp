#pragma once
#include "core/public/corevector.h"
#include "presonus/uc/meta_element.hpp"
namespace Presonus::UC {
// Portable source model; original ordinary return declarations/ARM layout
// pending.
class ElementFactory {
public:
  ElementFactory();
  ~ElementFactory();
  static ElementFactory &instance();
  const MetaElement &getMetaElement(const char *name) const;
  Element *createElement(const char *name);

private:
  Core::Vector<MetaElement> classes_;
};
} // namespace Presonus::UC
