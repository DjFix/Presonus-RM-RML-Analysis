#pragma once
#include "presonus/uc/element.hpp"
namespace Presonus::UC {
class ForEachStatement : public Element {
public:
  explicit ForEachStatement(const MetaElement &metadata);
  ~ForEachStatement() override;
  bool load(const ElementAttributes &) override;
  bool save(ElementAttributes &) const override;

private:
  int min_ = 0;
  int max_ = 0;
};
} // namespace Presonus::UC
