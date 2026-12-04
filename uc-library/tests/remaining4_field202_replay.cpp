#ifdef NDEBUG
#error "Canonical replay requires active assertions"
#endif
#include "presonus/panel/FieldElement.hpp"
#include "presonus/panel/LCDManager.hpp"
#include <cassert>
#include <fstream>
#include <iostream>
using namespace Presonus::Panel;
using Core::Portable::Parameter;
struct Param : Core::Portable::NumericParam {
  static const Core::Portable::ParamInfo &info() {
    static const Core::Portable::ParamInfo value{};
    return value;
  }
  Param() : NumericParam(info()) {}
  void emit(int msg) { signal(msg); }
  int count() const { return observerList.count(); }
  Core::Portable::IParamObserver *observer() { return observerList.at(0); }
};
struct Lookup : ILCDDelegate {
  Parameter *value = nullptr;
  Parameter *lookupElementParameter(const char *) const override {
    return value;
  }
};
struct Field : FieldElement {
  Field(LCDManager *m) : FieldElement("bounded", m) {}
  Parameter *result = nullptr;
  int calls = 0;
  Parameter *getParam() override {
    ++calls;
    return result;
  }
};
int main(int argc, char **argv) {
  assert(argc == 2);
  std::ifstream input(argv[1]);
  assert(input);
  int cached, sender, result, msg, expectedCached, dirty, calls, removals;
  int cases = 0;
  while (input >> cached >> sender >> result >> msg >> expectedCached >>
         dirty >> calls >> removals) {
    Param a, b;
    Parameter *ptr[] = {nullptr, &a, &b};
    Lookup lookup;
    lookup.value = ptr[cached];
    LCDManager manager(LCDManager::SourcePortConstruction{});
    manager.setDelegate(&lookup);
    Field field(&manager);
    assert(field.FieldElement::getParam() == ptr[cached]);
    // Obtain the real adjusted observer through the actual provider
    // registration.
    if (!cached) {
      lookup.value = &a;
      field.FieldElement::getParam();
      lookup.value = nullptr;
      field.setRefreshParameter(true);
      field.FieldElement::getParam();
      field.setRefreshParameter(false);
    }
    lookup.value = ptr[cached];
    field.FieldElement::getParam();
    Core::Portable::IParamObserver *observer = nullptr;
    if (cached)
      observer = static_cast<Param *>(ptr[cached])->observer();
    else {
      lookup.value = &a;
      field.FieldElement::getParam();
      observer = a.observer();
      lookup.value = nullptr;
      field.setRefreshParameter(true);
      field.FieldElement::getParam();
      field.setRefreshParameter(false);
    }
    auto *source = static_cast<Param *>(ptr[sender]);
    if (source->count() == 0)
      source->addObserver(observer);
    field.result = ptr[result];
    field.setDirty(0);
    source->emit(msg);
    assert(field.cachedParameter() == ptr[expectedCached]);
    assert(field.elementState().dirty == static_cast<unsigned>(dirty));
    assert(field.calls == calls);
    assert(source->count() == 1 - removals);
    source->removeObserver(observer);
    ++cases;
  }
  // Refresh uses the actual lookup/rebinding path and synchronous CCL signal.
  {
    Param a, b;
    Lookup lookup;
    lookup.value = &a;
    LCDManager manager(LCDManager::SourcePortConstruction{});
    manager.setDelegate(&lookup);
    FieldElement field("refresh", &manager);
    assert(field.getParam() == &a);
    lookup.value = &b;
    field.setRefreshParameter(true);
    field.setDirty(0);
    a.changed();
    assert(field.cachedParameter() == &b && a.count() == 0 && b.count() == 1);
    field.setDirty(0);
    b.changed();
    assert(field.elementState().dirty == 1);
  }
  {
    Lookup lookup;
    auto *parameter = new Param;
    lookup.value = parameter;
    LCDManager manager(LCDManager::SourcePortConstruction{});
    manager.setDelegate(&lookup);
    Field field(&manager);
    field.FieldElement::getParam();
    delete parameter;
    assert(field.cachedParameter() == nullptr && field.calls == 0);
  }
  // A foreign actual provider destruction removes its registered observer
  // without clearing the independently cached live parameter.
  {
    Param own;
    auto *foreign = new Param;
    Lookup lookup;
    lookup.value = &own;
    LCDManager manager(LCDManager::SourcePortConstruction{});
    manager.setDelegate(&lookup);
    Field field(&manager);
    field.FieldElement::getParam();
    foreign->addObserver(own.observer());
    delete foreign;
    assert(field.cachedParameter() == &own && field.calls == 0);
  }
  assert(cases == 216);
  std::cout << "portable provider cases " << cases
            << " plus refresh and actual destruction\n";
}
