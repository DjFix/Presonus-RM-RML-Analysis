#include "presonus/uc/RootElement.hpp"
#include "presonus/uc/ComponentElement.hpp"
#include "presonus/uc/DataElement.hpp"
#include "presonus/uc/IncludeElement.hpp"
#include "presonus/uc/ParamElement.hpp"
#include "presonus/uc/ParamListElement.hpp"
#include "presonus/uc/StringListElement.hpp"
#include "presonus/uc/TemplateElement.hpp"
#include "presonus/uc/meta_element.hpp"
namespace Presonus::UC {
using Access = presonus::uc::ElementAccess;
RootElement::RootElement() : Element(MetaElement::Unknown()) {}
RootElement::~RootElement() = default;
Element *RootElement::getRoot() const {
  return const_cast<RootElement *>(this);
}
bool RootElement::load(const ElementAttributes &a) {
  namespace_ = a.lookupName("namespace");
  localization_ = a.lookupName("localization");
  return Element::load(a);
}
bool RootElement::save(ElementAttributes &a) const {
  a.storeName("namespace", namespace_.str());
  a.storeName("localization", localization_.str());
  return Element::save(a);
}
Element *RootElement::getDefinitions() {
  if (!definitions_)
    definitions_ = findClassElement("uc:Definitions", true);
  return definitions_;
}
Element *RootElement::getParameters() {
  if (!parameters_)
    parameters_ = findClassElement("uc:Parameters", true);
  return parameters_;
}
Element *RootElement::getTemplates() {
  if (!templates_)
    templates_ = findClassElement("uc:Templates", true);
  return templates_;
}
void RootElement::merge(RootElement &source) {
  getDefinitions()->takeElements(*source.getDefinitions());
  getParameters()->takeElements(*source.getParameters());
  getTemplates()->takeElements(*source.getTemplates());
}
void RootElement::getIncludes(Core::Vector<IncludeElement *> &out) const {
  for (int i = 0; i < Access::childCount(*this); ++i) {
    auto *p = Access::childAt(*this, i);
    if (p->isElementClass("xi:include"))
      out.add(static_cast<IncludeElement *>(p));
  }
}
TemplateElement *RootElement::findTemplateElement(const char *name) const {
  return static_cast<TemplateElement *>(
      const_cast<RootElement *>(this)->getTemplates()->findChild(name));
}
ParamListElement *RootElement::findParamListElement(const char *name) const {
  return static_cast<ParamListElement *>(
      const_cast<RootElement *>(this)->getParameters()->findChild(name));
}
DataElement *RootElement::findDataElement(const char *name) const {
  auto *p = const_cast<RootElement *>(this)->getDefinitions()->findChild(name);
  return p && p->isElementClass("uc:Data") ? static_cast<DataElement *>(p)
                                           : nullptr;
}
ParamRangeElement *RootElement::findParamRange(const char *name) const {
  auto *p = const_cast<RootElement *>(this)->getDefinitions()->findChild(name);
  return p && p->isElementClass("uc:Range")
             ? static_cast<ParamRangeElement *>(p)
             : nullptr;
}
StringListElement *RootElement::findStringListElement(const char *name) const {
  auto *p = const_cast<RootElement *>(this)->getDefinitions()->findChild(name);
  return p && p->isElementClass("uc:StringList")
             ? static_cast<StringListElement *>(p)
             : nullptr;
}
const char *
RootElement::getParamListName(const ComponentElement &component) const {
  if (*component.paramListName())
    return component.paramListName();
  auto *t = findTemplateElement(component.templateName());
  return t ? t->paramListName() : nullptr;
}
void RootElement::collectTemplates(Core::Vector<TemplateElement *> &out,
                                   const char *name) const {
  auto *current = findTemplateElement(name);
  if (!current)
    return;
  out.add(current);
  while (*current->inheritName()) {
    current = findTemplateElement(current->inheritName());
    if (!current)
      return;
    for (auto *p : out)
      if (p == current)
        return;
    out.insertAt(0, current);
  }
}
void RootElement::getInheritedParamLists(Core::Vector<ParamListElement *> &out,
                                         const char *name) const {
  Core::CString64 current(name);
  while (!current.isEmpty()) {
    auto *list = findParamListElement(current.str());
    if (!list)
      break;
    out.add(list);
    if (*list->mixinName())
      if (auto *mixin = findParamListElement(list->mixinName()))
        out.add(mixin);
    current = list->inheritName();
  }
  for (int i = 0; i < out.count() / 2; ++i) {
    auto *p = out.at(i);
    out.at(i) = out.at(out.count() - 1 - i);
    out.at(out.count() - 1 - i) = p;
  }
}
void RootElement::collectParameters(ParamElementCollection &out,
                                    const char *name) {
  Core::Vector<ParamListElement *> lists;
  getInheritedParamLists(lists, name);
  for (auto *list : lists)
    for (int i = 0; i < Access::childCount(*list); ++i)
      out.add(static_cast<ParamElement *>(Access::childAt(*list, i)));
}
void RootElement::collectParameters(ParamElementCollection &out,
                                    const ComponentElement &component) {
  collectParameters(out, getParamListName(component));
  auto *list = const_cast<ComponentElement &>(component).findClassElement(
      "uc:ParamList", false);
  if (list && list->isElementClass("uc:ParamList"))
    for (int i = 0; i < Access::childCount(*list); ++i)
      out.add(static_cast<ParamElement *>(Access::childAt(*list, i)));
}
void RootElement::collectRanges(ParamRangeCollection &out) {
  auto *defs = getDefinitions();
  for (int i = 0; i < Access::childCount(*defs); ++i) {
    auto *p = Access::childAt(*defs, i);
    if (p->isElementClass("uc:Range"))
      out.add(static_cast<ParamRangeElement *>(p));
  }
}
void RootElement::collectStrings(StringListCollection &out) {
  auto *defs = getDefinitions();
  for (int i = 0; i < Access::childCount(*defs); ++i) {
    auto *p = Access::childAt(*defs, i);
    if (p->isElementClass("uc:StringList"))
      out.add(static_cast<StringListElement *>(p));
  }
}
} // namespace Presonus::UC
