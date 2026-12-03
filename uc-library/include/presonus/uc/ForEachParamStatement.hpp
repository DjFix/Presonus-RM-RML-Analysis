#pragma once
#include "presonus/uc/element.hpp"
namespace Presonus::UC {
class ForEachParamStatement : public Element {
public:
  explicit ForEachParamStatement(const MetaElement &metadata);
  ~ForEachParamStatement() override;
  bool load(const ElementAttributes &) override;
  bool save(ElementAttributes &) const override;

private:
  Core::CString64 component_;
  Core::CString64 name_;
  int flags_ = 0;
};
} // namespace Presonus::UC
