#pragma once
#include "presonus/uc/element.hpp"
namespace Presonus::UC {
class ParamListElement : public Element {
public:
  explicit ParamListElement(const MetaElement &metadata);
  ~ParamListElement() override;
  bool load(const ElementAttributes &) override;
  bool save(ElementAttributes &) const override;
  int getParamCount() const;
  Core::CString64 getTopLevelListName() const;
  // Independent typed access to source-model fields; zero original credit.
  const char *inheritName() const { return inherit_.str(); }
  const char *mixinName() const { return mixin_.str(); }
  int startTag() const { return starttag_; }

private:
  Core::CString64 inherit_;
  Core::CString64 mixin_;
  int starttag_ = 0;
};
} // namespace Presonus::UC
