#include "presonus/uc/ForEachStatement.hpp"
namespace Presonus::UC {
ForEachStatement::ForEachStatement(const MetaElement &m) : Element(m) {}
ForEachStatement::~ForEachStatement() = default;
bool ForEachStatement::load(const ElementAttributes &a) {
  double min = 0, max = 0;
  parseValue(min, a.lookupName("min"));
  parseValue(max, a.lookupName("max"));
  min_ = static_cast<int>(min);
  max_ = static_cast<int>(max);
  return Element::load(a);
}
bool ForEachStatement::save(ElementAttributes &a) const {
  Core::CString32 min, max;
  min.appendFormat("%d", min_);
  max.appendFormat("%d", max_);
  a.storeName("min", min.str());
  a.storeName("max", max.str());
  return Element::save(a);
}
} // namespace Presonus::UC
