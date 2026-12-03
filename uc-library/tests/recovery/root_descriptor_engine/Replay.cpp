#include "core/public/corevector.h"
#include "presonus/uc/ComponentElement.hpp"
#include "presonus/uc/DataElement.hpp"
#include "presonus/uc/ElementFactory.hpp"
#include "presonus/uc/FallbackElement.hpp"
#include "presonus/uc/ForEachParamStatement.hpp"
#include "presonus/uc/ForEachStatement.hpp"
#include "presonus/uc/IncludeElement.hpp"
#include "presonus/uc/ParamElement.hpp"
#include "presonus/uc/ParamListElement.hpp"
#include "presonus/uc/ParamRangeElement.hpp"
#include "presonus/uc/RootElement.hpp"
#include "presonus/uc/StringElement.hpp"
#include "presonus/uc/StringListElement.hpp"
#include "presonus/uc/TemplateElement.hpp"
#include <iomanip>
#include <iostream>
#include <map>
#include <memory>
#include <sstream>
#include <string>
#include <vector>
using namespace Presonus::UC;
using A = presonus::uc::ElementAccess;
static int deletes = 0;
static bool fail_arrays = false;
extern "C" void *__real__Znam(std::size_t);
extern "C" void *__wrap__Znam(std::size_t n) {
  if (fail_arrays)
    throw std::bad_alloc();
  return __real__Znam(n);
}
extern "C" void __real__ZdlPv(void *);
extern "C" void __wrap__ZdlPv(void *p) {
  if (p)
    ++deletes;
  __real__ZdlPv(p);
}
static std::string hex(const std::string &s) {
  if (s.empty())
    return "-";
  std::ostringstream o;
  for (unsigned char c : s)
    o << std::hex << std::setw(2) << std::setfill('0') << int(c);
  return o.str();
}
static std::string unhex(std::string s) {
  if (s == "-")
    return {};
  std::string r;
  for (size_t i = 0; i < s.size(); i += 2)
    r += char(std::stoi(s.substr(i, 2), nullptr, 16));
  return r;
}
struct Attr : ElementAttributes {
  std::map<std::string, std::string> values;
  mutable std::string trace;
  const char *lookupName(const char *key) const override {
    trace += "lookup:" + std::string(key) + ",";
    auto i = values.find(key);
    return i == values.end() ? nullptr : i->second.c_str();
  }
  void storeName(const char *k, const char *v) override {
    trace += "store:" + std::string(k) + ",";
    values[k] = v ? v : "";
  }
};
static std::string dump(const Attr &a) {
  std::string r = a.trace + "|";
  for (auto &[k, v] : a.values)
    r += k + "=" + hex(v) + ",";
  return r;
}
static Element *
make(const char *c,
     std::initializer_list<std::pair<const char *, const char *>> values = {}) {
  auto *p = ElementFactory::instance().createElement(c);
  Attr a;
  for (auto &[k, v] : values)
    a.values[k] = v;
  p->load(a);
  return p;
}
static std::string names(const Element &e) {
  std::string r;
  for (int i = 0; i < A::childCount(e); ++i)
    r += std::string(A::name(*A::childAt(e, i))) + ",";
  return r;
}
template <class T> static std::string names(const Core::Vector<T *> &v) {
  std::string r;
  for (auto *p : v)
    r += std::string(A::name(*p)) + ",";
  return r;
}
static const char *classes[] = {
    "uc:Param",       "uc:Range",      "uc:Data",         "uc:String",
    "uc:StringList",  "uc:ParamList",  "uc:Template",     "uc:Component",
    "uc:Definitions", "uc:Parameters", "uc:Templates",    "xi:include",
    "xi:fallback",    "uc:foreach",    "uc:foreachparam", "missing"};
static std::string dynamic(Element *p) {
  if (dynamic_cast<ParamElement *>(p))
    return "uc:Param";
  if (dynamic_cast<ParamRangeElement *>(p))
    return "uc:Range";
  if (dynamic_cast<ParamListElement *>(p))
    return "uc:ParamList";
  if (dynamic_cast<ComponentElement *>(p))
    return "uc:Component";
  if (dynamic_cast<TemplateElement *>(p))
    return "uc:Template";
  if (dynamic_cast<DataElement *>(p))
    return "uc:Data";
  if (dynamic_cast<StringElement *>(p))
    return "uc:String";
  if (dynamic_cast<StringListElement *>(p))
    return "uc:StringList";
  if (dynamic_cast<IncludeElement *>(p))
    return "xi:include";
  if (dynamic_cast<FallbackElement *>(p))
    return "xi:fallback";
  if (dynamic_cast<ForEachStatement *>(p))
    return "uc:foreach";
  if (dynamic_cast<ForEachParamStatement *>(p))
    return "uc:foreachparam";
  return "Element";
}
struct World {
  RootElement root;
  ComponentElement *component;
  ParamElement *param;
  ParamListElement *derived;
  World() {
    auto *base = make("uc:ParamList", {{"id", "base"}, {"starttag", "10"}});
    base->addChild(make("uc:Param", {{"id", "p0"}}));
    root.getParameters()->addChild(base);
    auto *mix = make("uc:ParamList", {{"id", "mix"}});
    mix->addChild(make("uc:Param", {{"id", "pm"}}));
    root.getParameters()->addChild(mix);
    derived = static_cast<ParamListElement *>(
        make("uc:ParamList", {{"id", "derived"},
                              {"inherit", "base"},
                              {"mixin", "mix"},
                              {"starttag", "30"}}));
    param = static_cast<ParamElement *>(make(
        "uc:Param",
        {{"id", "p1"}, {"range", "gain"}, {"min", "-2"}, {"curve", "log"}}));
    derived->addChild(param);
    root.getParameters()->addChild(derived);
    root.getTemplates()->addChild(
        make("uc:Template", {{"id", "t0"}, {"paramlist", "base"}}));
    root.getTemplates()->addChild(
        make("uc:Template",
             {{"id", "t1"}, {"inherit", "t0"}, {"paramlist", "derived"}}));
    component = static_cast<ComponentElement *>(
        make("uc:Component", {{"id", "component"}, {"template", "t1"}}));
    auto *inlineList = make("uc:ParamList");
    inlineList->addChild(make("uc:Param", {{"id", "inline"}}));
    component->addChild(inlineList);
    root.addChild(component);
    root.getDefinitions()->addChild(make("uc:Range", {{"id", "gain"},
                                                      {"min", "-10"},
                                                      {"max", "10"},
                                                      {"mid", "2"},
                                                      {"def", "3"},
                                                      {"steps", "4"},
                                                      {"units", "dB"},
                                                      {"curve", "linear"}}));
    root.getDefinitions()->addChild(make("uc:Data", {{"id", "data"}}));
    root.getDefinitions()->addChild(make("uc:StringList", {{"id", "strings"}}));
    auto *inc = make("xi:include", {{"id", "include"}});
    auto *fallback = make("xi:fallback");
    fallback->addChild(make("xi:include", {{"id", "fallback"}}));
    inc->addChild(fallback);
    root.addChild(inc);
  }
};
int main(int argc, char **argv) {
  std::string mode = argv[1];
  if (mode == "provider") {
    std::string kind = argv[2], text = unhex(argv[3]);
    if (kind == "memory") {
      Core::IO::MemoryStream stream(static_cast<unsigned>(std::stoul(text)));
      std::cout << stream.getMemoryGrow() << " " << stream.getPosition() << " "
                << stream.getBytesWritten();
    } else if (kind == "enumparse")
      std::cout << Core::EnumInfo::parseMultiple(
          Core::ConstString(text.c_str()), ParamElement::flagsEnum);
    else if (kind == "enumprint") {
      Core::CString128 s;
      Core::EnumInfo::printMultiple(s, std::stoi(text),
                                    ParamElement::flagsEnum);
      std::cout << hex(s.str());
    } else if (kind == "vector") {
      Core::Vector<int> v;
      bool ok = v.resize(std::stoi(text));
      std::cout << ok << " " << v.getCapacity();
    } else {
      int n = std::stoi(kind);
      if (n == 32) {
        Core::CString32 s(text.c_str());
        std::cout << hex(s.str());
      } else if (n == 64) {
        Core::CString64 s(text.c_str());
        std::cout << hex(s.str());
      } else if (n == 128) {
        Core::CString128 s(text.c_str());
        std::cout << hex(s.str());
      } else {
        Core::CString256 s(text.c_str());
        std::cout << hex(s.str());
      }
    }
    return 0;
  }
  if (mode == "attrs" || mode == "ctor") {
    std::string cls = argv[2];
    std::unique_ptr<Element> p;
    if (cls == "Root")
      p = std::make_unique<RootElement>();
    else
      p.reset(ElementFactory::instance().createElement(cls.c_str()));
    Attr a;
    if (mode == "attrs") {
      for (int i = 3; i + 1 < argc; i += 2)
        a.values[argv[i]] = unhex(argv[i + 1]);
      p->load(a);
    }
    p->save(a);
    std::cout << dump(a);
    if (auto *param = dynamic_cast<ParamElement *>(p.get()))
      std::cout << "|tag=" << param->getTag();
    return 0;
  }
  if (mode == "factorydtor") {
    {
      ElementFactory f;
    }
    std::cout << "1";
    return 0;
  }
  if (mode == "registry") {
    ElementFactory f;
    for (auto *c : classes) {
      std::unique_ptr<Element> p(f.createElement(c));
      std::cout << c << ":" << p->getMetaElement().className() << ":"
                << dynamic(p.get()) << ",";
    }
    return 0;
  }
  if (mode == "creator") {
    std::string c = argv[2];
    const auto &m = ElementFactory::instance().getMetaElement(c.c_str());
    Element *p = nullptr;
#define CREATE(T, N)                                                           \
  if (c == N)                                                                  \
  p = Element::createElement<T>(m)
    CREATE(ParamElement, "uc:Param");
    CREATE(ParamRangeElement, "uc:Range");
    CREATE(DataElement, "uc:Data");
    CREATE(StringElement, "uc:String");
    CREATE(StringListElement, "uc:StringList");
    CREATE(ParamListElement, "uc:ParamList");
    CREATE(TemplateElement, "uc:Template");
    CREATE(ComponentElement, "uc:Component");
    CREATE(IncludeElement, "xi:include");
    CREATE(FallbackElement, "xi:fallback");
    CREATE(ForEachStatement, "uc:foreach");
    CREATE(ForEachParamStatement, "uc:foreachparam");
    CREATE(Element, "uc:Definitions");
    std::unique_ptr<Element> owned(p);
    std::cout << dynamic(p) << ":" << p->getMetaElement().className();
    return 0;
  }
  if (mode == "unknown") {
    auto &m = MetaElement::Unknown();
    std::unique_ptr<Element> p(m.create());
    std::cout << hex(m.className()) << ":" << dynamic(p.get()) << ":"
              << (&m == &MetaElement::Unknown());
    return 0;
  }
  if (mode == "dtor") {
    std::string c = argv[2];
    auto *p = c == "Root" ? static_cast<Element *>(new RootElement)
                          : ElementFactory::instance().createElement(c.c_str());
    for (int i = 0; i < std::stoi(argv[4]); ++i)
      p->addChild(make("uc:String", {{"text", "child"}}));
    int before = deletes;
    if (std::string(argv[3]) == "D0")
      delete p;
    else {
      p->~Element();
    }
    std::cout << deletes - before;
    return 0;
  }
  if (mode == "findclass") {
    Element e(MetaElement::Unknown());
    auto *a = e.findClassElement("uc:Param", false);
    auto *b = e.findClassElement("uc:Param", true);
    auto *c = e.findClassElement("uc:Param", true);
    auto *d = e.findClassElement("missing", true);
    std::cout << (a == nullptr) << " " << (b == c) << " " << dynamic(b) << " "
              << dynamic(d) << " " << A::childCount(e);
    return 0;
  }
  if (mode == "takefail") {
    Element a(MetaElement::Unknown()), b(MetaElement::Unknown());
    a.addChild(make("uc:Param", {{"id", "a"}}));
    for (int i = 0; i < 6; ++i)
      b.addChild(make("uc:Param"));
    bool caught = false;
    fail_arrays = true;
    try {
      a.takeElements(b);
    } catch (const std::bad_alloc &) {
      caught = true;
    }
    fail_arrays = false;
    int owners = 0;
    for (int i = 0; i < A::childCount(b); ++i)
      owners += A::parent(*A::childAt(b, i)) == &b;
    std::cout << caught << ":" << A::childCount(a) << ":" << A::childCount(b)
              << ":" << owners;
    return 0;
  }
  if (mode == "take") {
    Element a(MetaElement::Unknown()), b(MetaElement::Unknown());
    a.addChild(make("uc:Param", {{"id", "a"}}));
    b.addChild(make("uc:Param", {{"id", "b"}}));
    b.addChild(make("uc:Param", {{"id", "c"}}));
    a.takeElements(b);
    std::cout << names(a) << "|" << A::childCount(b) << "|"
              << (A::parent(*A::childAt(a, 1)) == &a);
    return 0;
  }
  World w;
  auto &r = w.root;
  std::string op = argv[2];
  std::string variant = argc > 3 ? argv[3] : "";
  std::unique_ptr<Element> detached;
  if (op == "range" && !variant.empty()) {
    Attr a;
    a.values = {{"id", "p1"}, {"range", "gain"}};
    if (variant == "local") {
      a.values = {{"id", "p1"},    {"min", "-3"},   {"max", "17"},
                  {"mid", "8"},    {"def", "9"},    {"steps", "7"},
                  {"units", "LU"}, {"curve", "EXP"}};
      detached.reset(make("uc:Param"));
      w.param = static_cast<ParamElement *>(detached.get());
    } else if (variant == "missing")
      a.values["range"] = "missing";
    else {
      std::map<std::string, std::string> values = {
          {"min", "-3"},  {"max", "17"},   {"mid", "8"},    {"def", "9"},
          {"steps", "7"}, {"units", "LU"}, {"curve", "EXP"}};
      a.values[variant] = values.at(variant);
    }
    w.param->load(a);
  }
  if (variant == "detached") {
    if (op == "tag" || op == "parentList") {
      detached.reset(make("uc:Param", {{"id", "detached"}}));
      w.param = static_cast<ParamElement *>(detached.get());
    }
    if (op == "top") {
      detached.reset(
          make("uc:ParamList", {{"id", "detached"}, {"inherit", "missing"}}));
      w.derived = static_cast<ParamListElement *>(detached.get());
    }
  }
  if (op == "paramName" && !variant.empty()) {
    Attr a;
    a.values = {{"id", "component"},
                {"template", variant == "missing" ? "missing" : "t1"},
                {"paramlist", variant == "direct" ? "base" : ""}};
    w.component->load(a);
  }
  if (op == "templates" && variant == "cycle") {
    Attr a;
    a.values = {{"id", "t0"}, {"inherit", "t1"}, {"paramlist", "base"}};
    r.findTemplateElement("t0")->load(a);
  }
  if (variant == "empty" &&
      (op == "ranges" || op == "strings" || op == "includes")) {
    RootElement empty;
    if (op == "ranges") {
      ParamRangeCollection v;
      empty.collectRanges(v);
      std::cout << names(static_cast<Core::Vector<ParamRangeElement *> &>(v));
    }
    if (op == "strings") {
      StringListCollection v;
      empty.collectStrings(v);
      std::cout << names(static_cast<Core::Vector<StringListElement *> &>(v));
    }
    if (op == "includes") {
      Core::Vector<IncludeElement *> v;
      empty.getIncludes(v);
      std::cout << names(v);
    }
    return 0;
  }
  if (op == "componentParams" && variant == "empty") {
    ComponentElement empty(
        ElementFactory::instance().getMetaElement("uc:Component"));
    ParamElementCollection v;
    r.collectParameters(v, empty);
    std::cout << names(static_cast<Core::Vector<ParamElement *> &>(v));
    return 0;
  }
  if ((op == "fallback" || op == "firstInclude") && !variant.empty()) {
    std::unique_ptr<Element> own(
        make(op == "fallback" ? "xi:include" : "xi:fallback"));
    if (variant == "wrong") {
      own->addChild(make("uc:Param"));
      own->addChild(make("xi:include"));
    }
    auto *p =
        op == "fallback"
            ? static_cast<IncludeElement *>(own.get())->getFallbackInclude()
            : static_cast<FallbackElement *>(own.get())
                  ->getFirstIncludeElement();
    std::cout << (p ? A::name(*p) : "-");
    return 0;
  }
  if (op == "getRoot")
    std::cout << (r.getRoot() == &r);
  else if (op == "getTemplates" || op == "getParameters" ||
           op == "getDefinitions") {
    auto *p = op == "getTemplates"    ? r.getTemplates()
              : op == "getParameters" ? r.getParameters()
                                      : r.getDefinitions();
    std::cout << p->getMetaElement().className() << ":" << names(*p);
  } else if (op == "findTemplate") {
    auto *a = r.findTemplateElement("t1");
    std::cout << A::name(*a) << ":"
              << (r.findTemplateElement("missing") == nullptr);
  } else if (op == "findList") {
    auto *a = r.findParamListElement("derived");
    std::cout << A::name(*a) << ":"
              << (r.findParamListElement("missing") == nullptr);
  } else if (op == "findRange")
    std::cout << A::name(*r.findParamRange("gain")) << ":"
              << (r.findParamRange("data") == nullptr) << ":"
              << (r.findParamRange("missing") == nullptr);
  else if (op == "findData")
    std::cout << A::name(*r.findDataElement("data")) << ":"
              << (r.findDataElement("gain") == nullptr) << ":"
              << (r.findDataElement("missing") == nullptr);
  else if (op == "findStrings")
    std::cout << A::name(*r.findStringListElement("strings")) << ":"
              << (r.findStringListElement("gain") == nullptr) << ":"
              << (r.findStringListElement("missing") == nullptr);
  else if (op == "templates") {
    Core::Vector<TemplateElement *> v;
    r.collectTemplates(v, variant == "missing" ? "missing" : "t1");
    std::cout << names(v);
  } else if (op == "lists") {
    Core::Vector<ParamListElement *> v;
    r.getInheritedParamLists(v, variant == "missing" ? "missing" : "derived");
    std::cout << names(v);
  } else if (op == "paramName")
    std::cout << (r.getParamListName(*w.component)
                      ? r.getParamListName(*w.component)
                      : "-");
  else if (op == "params" || op == "componentParams") {
    ParamElementCollection v;
    if (op == "params")
      r.collectParameters(v, variant == "missing" ? "missing" : "derived");
    else
      r.collectParameters(v, *w.component);
    std::cout << names(static_cast<Core::Vector<ParamElement *> &>(v));
  } else if (op == "ranges") {
    ParamRangeCollection v;
    r.collectRanges(v);
    std::cout << names(static_cast<Core::Vector<ParamRangeElement *> &>(v));
  } else if (op == "strings") {
    StringListCollection v;
    r.collectStrings(v);
    std::cout << names(static_cast<Core::Vector<StringListElement *> &>(v));
  } else if (op == "includes") {
    Core::Vector<IncludeElement *> v;
    r.getIncludes(v);
    std::cout << names(v);
  } else if (op == "fallback" || op == "firstInclude") {
    auto *inc =
        static_cast<IncludeElement *>(r.findClassElement("xi:include", false));
    std::cout << A::name(*inc->getFallbackInclude());
  } else if (op == "tag") {
    std::cout << w.param->getTag() << ":";
    w.param->setTag(-7);
    std::cout << w.param->getTag();
  } else if (op == "parentList")
    std::cout << (w.param->getParamList() ? A::name(*w.param->getParamList())
                                          : "-");
  else if (op == "count")
    std::cout << w.derived->getParamCount();
  else if (op == "top")
    std::cout << w.derived->getTopLevelListName().str();
  else if (op == "range") {
    ParamRange v;
    w.param->getRange(v);
    std::cout << v.minimum << ":" << v.maximum << ":" << v.midpoint << ":"
              << v.defaultValue << ":" << v.steps << ":" << v.units.str() << ":"
              << v.curve.str();
  } else if (op == "merge") {
    RootElement s;
    s.getDefinitions()->addChild(make("uc:Data", {{"id", "new"}}));
    r.merge(s);
    std::cout << names(*r.getDefinitions()) << "|"
              << A::childCount(*s.getDefinitions());
  } else
    return 2;
}
