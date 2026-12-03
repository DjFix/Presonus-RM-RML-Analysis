#include "presonus/uc/ElementFactory.hpp"
#include "presonus/uc/ComponentElement.hpp"
#include "presonus/uc/DataElement.hpp"
#include "presonus/uc/FallbackElement.hpp"
#include "presonus/uc/ForEachParamStatement.hpp"
#include "presonus/uc/ForEachStatement.hpp"
#include "presonus/uc/IncludeElement.hpp"
#include "presonus/uc/ParamElement.hpp"
#include "presonus/uc/ParamListElement.hpp"
#include "presonus/uc/ParamRangeElement.hpp"
#include "presonus/uc/StringElement.hpp"
#include "presonus/uc/StringListElement.hpp"
#include "presonus/uc/TemplateElement.hpp"
namespace Presonus::UC {
template <class T>
Element *Element::createElement(const MetaElement &metadata) {
  return new T(metadata);
}
template Element *Element::createElement<Element>(const MetaElement &);
template Element *Element::createElement<ParamElement>(const MetaElement &);
template Element *
Element::createElement<ParamRangeElement>(const MetaElement &);
template Element *Element::createElement<DataElement>(const MetaElement &);
template Element *Element::createElement<StringElement>(const MetaElement &);
template Element *
Element::createElement<StringListElement>(const MetaElement &);
template Element *Element::createElement<ParamListElement>(const MetaElement &);
template Element *Element::createElement<TemplateElement>(const MetaElement &);
template Element *Element::createElement<ComponentElement>(const MetaElement &);
template Element *Element::createElement<IncludeElement>(const MetaElement &);
template Element *Element::createElement<FallbackElement>(const MetaElement &);
template Element *Element::createElement<ForEachStatement>(const MetaElement &);
template Element *
Element::createElement<ForEachParamStatement>(const MetaElement &);
ElementFactory::ElementFactory() {
  classes_.add(MetaElement("uc:Param", &Element::createElement<ParamElement>));
  classes_.add(
      MetaElement("uc:Range", &Element::createElement<ParamRangeElement>));
  classes_.add(MetaElement("uc:Data", &Element::createElement<DataElement>));
  classes_.add(
      MetaElement("uc:String", &Element::createElement<StringElement>));
  classes_.add(
      MetaElement("uc:StringList", &Element::createElement<StringListElement>));
  classes_.add(
      MetaElement("uc:ParamList", &Element::createElement<ParamListElement>));
  classes_.add(
      MetaElement("uc:Template", &Element::createElement<TemplateElement>));
  classes_.add(
      MetaElement("uc:Component", &Element::createElement<ComponentElement>));
  classes_.add(MetaElement("uc:Definitions", &Element::createElement<Element>));
  classes_.add(MetaElement("uc:Parameters", &Element::createElement<Element>));
  classes_.add(MetaElement("uc:Templates", &Element::createElement<Element>));
  classes_.add(
      MetaElement("xi:include", &Element::createElement<IncludeElement>));
  classes_.add(
      MetaElement("xi:fallback", &Element::createElement<FallbackElement>));
  classes_.add(
      MetaElement("uc:foreach", &Element::createElement<ForEachStatement>));
  classes_.add(MetaElement("uc:foreachparam",
                           &Element::createElement<ForEachParamStatement>));
}
ElementFactory::~ElementFactory() = default;
ElementFactory &ElementFactory::instance() {
  static ElementFactory theInstance;
  return theInstance;
}
const MetaElement &ElementFactory::getMetaElement(const char *name) const {
  for (const auto &metadata : classes_)
    if (metadata.isClass(name))
      return metadata;
  return MetaElement::Unknown();
}
Element *ElementFactory::createElement(const char *name) {
  return getMetaElement(name).create();
}
} // namespace Presonus::UC
