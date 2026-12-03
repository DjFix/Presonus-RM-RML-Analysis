#pragma once
#include "presonus/uc/DescriptorCollections.hpp"
#include "presonus/uc/element.hpp"
namespace Presonus::UC {
class IncludeElement;
class TemplateElement;
class ComponentElement;
class ParamListElement;
class ParamRangeElement;
class DataElement;
class StringListElement;
// Portable source model. Complete original layout and ordinary return types
// pending.
class RootElement : public Element {
public:
  RootElement();
  ~RootElement() override;
  Element *getRoot() const override;
  bool load(const ElementAttributes &) override;
  bool save(ElementAttributes &) const override;
  Element *getDefinitions();
  Element *getTemplates();
  Element *getParameters();
  void merge(RootElement &source);
  void getIncludes(Core::Vector<IncludeElement *> &) const;
  TemplateElement *findTemplateElement(const char *) const;
  ParamListElement *findParamListElement(const char *) const;
  ParamRangeElement *findParamRange(const char *) const;
  DataElement *findDataElement(const char *) const;
  StringListElement *findStringListElement(const char *) const;
  const char *getParamListName(const ComponentElement &) const;
  void getInheritedParamLists(Core::Vector<ParamListElement *> &,
                              const char *) const;
  void collectTemplates(Core::Vector<TemplateElement *> &, const char *) const;
  void collectParameters(ParamElementCollection &, const char *);
  void collectParameters(ParamElementCollection &, const ComponentElement &);
  void collectRanges(ParamRangeCollection &);
  void collectStrings(StringListCollection &);

private:
  Core::CString64 namespace_;
  Core::CString64 localization_;
  Element *definitions_ = nullptr;
  Element *parameters_ = nullptr;
  Element *templates_ = nullptr;
};
} // namespace Presonus::UC
