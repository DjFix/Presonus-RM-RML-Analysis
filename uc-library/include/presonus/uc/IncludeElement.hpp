#pragma once
#include "presonus/uc/element.hpp"
namespace Presonus::UC {
class IncludeElement : public Element {
public:
  explicit IncludeElement(const MetaElement &metadata);
  ~IncludeElement() override;
  bool load(const ElementAttributes &) override;
  bool save(ElementAttributes &) const override;
  IncludeElement *getFallbackInclude() const;

private:
  Core::CString256 href_;
};
} // namespace Presonus::UC
