#pragma once
#include "core/public/coreenumdef.h"
#include "presonus/uc/ParamRangeElement.hpp"
namespace Presonus::UC {
class ParamListElement;
class ParamElement : public ParamRangeElement {
public:
  explicit ParamElement(const MetaElement &metadata);
  ~ParamElement() override;
  bool load(const ElementAttributes &) override;
  bool save(ElementAttributes &) const override;
  void setTag(int tag);
  int getTag() const;
  ParamListElement *getParamList() const;
  void getRange(ParamRange &output) const;
  static const Core::EnumInfo typeEnum[];
  static const Core::EnumInfo flagsEnum[];

private:
  Core::CString64 name_;
  Core::CString32 short_;
  int type_ = 0;
  int flags_ = 0;
  Core::CString32 range_;
  Core::CString64 classname_;
  int tag_ = 0;
};
} // namespace Presonus::UC
