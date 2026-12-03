#pragma once
#include "presonus/uc/element.hpp"
namespace Presonus::UC {
class IncludeElement;
class FallbackElement : public Element {
public:
  explicit FallbackElement(const MetaElement &metadata);
  ~FallbackElement() override;
  IncludeElement *getFirstIncludeElement() const;
};
} // namespace Presonus::UC
