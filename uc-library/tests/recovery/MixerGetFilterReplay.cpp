#define main existingMixerReplayMain
#include "../graph_trial08_mixer_tests.cpp"
#undef main
#include "presonus/mixer/ChannelParameterController.hpp"
#include "presonus/mixer/SceneFilter.hpp"
#include <array>
#include <cassert>
static std::vector<int> lookups;
extern "C" Parameter *
realLookup(const Component *,
           int) asm("__real__ZNK4Core8Portable9Component17getParameterByTagEi");
extern "C" Parameter *wrappedLookup(const Component *c, int tag) asm(
    "__wrap__ZNK4Core8Portable9Component17getParameterByTagEi");
extern "C" Parameter *wrappedLookup(const Component *c, int tag) {
  lookups.push_back(tag);
  return realLookup(c, tag);
}
struct CountedParam : NumericParam {
  int &reads;
  CountedParam(const ParamInfo &p, int &n) : NumericParam(p), reads(n) {}
  float getValue() const override {
    ++reads;
    return NumericParam::getValue();
  }
};
struct CountedSettings : Component {
  int reads = 0;
  void add(const ParamInfo &p) { paramList.add(new CountedParam(p, reads)); }
};
int main() {
  Services services;
  presonus::mixer_component_port::MixerState state;
  MixerComponent first(state, services), second(state, services);
  auto get = [](MixerComponent &m, int i, Component *c = nullptr) {
    return m.getFilter({i}, c);
  };
  bool failed = false;
  try {
    get(first, 4);
  } catch (const std::logic_error &) {
    failed = true;
  }
  assert(failed);
  CountedSettings settings;
  Component other;
  std::array<ParamInfo, 13> descriptors{};
  for (int i = 0; i < 13; ++i) {
    auto &p = descriptors[i];
    p.tag = i < 10 ? 7 + i : 46 + i - 10;
    p.type = ParamInfo::kFloat;
    p.minValue = 0;
    p.maxValue = 1;
    settings.add(p);
  }
  MixerComponentBase base;
  base.sceneSettings = &settings;
  first.bindFilterState(base);
  second.bindFilterState(base);
  // Structured observations compared directly with the independent ARM run.
  lookups.clear();
  settings.reads = 0;
  std::vector<IStorageFilter *> identities;
  const int selectors[] = {0, 1, 2, 3, 4, 4, 5, 6, 7, -1, 8, 1};
  const int instances[] = {0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 1, 1};
  presonus::mixer::ChannelState channelState;
  ChannelComponent channel(ChannelComponent::SourcePortConstruction{},
                           channelState);
  ChannelParameterController channel0(channel, 0), channel1(channel, 1);
  ParamInfo d{};
  d.type = ParamInfo::kFloat;
  d.minValue = 0;
  d.maxValue = 1;
  d.tag = 18;
  channel0.addParameters(&d, 1);
  channel1.addParameters(&d, 1);
  ParamInfo d2 = d;
  d2.tag = 2;
  channel0.addParameters(&d2, 1);
  channel1.addParameters(&d2, 1);
  lookups.clear();
  for (int i = 0; i < 12; ++i) {
    auto before = lookups.size();
    int reads = settings.reads;
    auto *f = get(instances[i] ? second : first, selectors[i],
                  i == 4 ? &other : nullptr);
    auto it = std::find(identities.begin(), identities.end(), f);
    int identity = int(it - identities.begin());
    if (it == identities.end())
      identities.push_back(f);
    std::vector<int> capture(lookups.begin() + before, lookups.end());
    std::cout << "{\"identity\":" << identity << ",\"capture\":[";
    for (unsigned j = 0; j < capture.size(); ++j)
      std::cout << (j ? "," : "") << capture[j];
    std::cout << "],\"refresh\":" << ((settings.reads - reads) / 10)
              << ",\"predicate\":[";
    if (selectors[i] == 1 || selectors[i] == 2 || selectors[i] == 3 ||
        selectors[i] < 0 || selectors[i] == 8) {
      int n = 0;
      for (auto *c : {&channel0, &channel1})
        for (int tag : {18, 2})
          std::cout << (n++ ? "," : "")
                    << int(f->shouldLoad(Parameter::kTypeID, nullptr,
                                         c->getParameterByTag(tag)));
    }
    std::cout << "],\"target\":"
              << (selectors[i] == 4
                      ? (f->shouldSave(123, nullptr, &other) ? 1 : 0)
                      : -1)
              << "}\n";
  }
  auto *scene = static_cast<SceneFilter *>(get(first, 0));
  assert(scene->mask() == 0);
  settings.getParameterByTag(7)->setValue(1, false);
  assert(get(first, 0) == scene && scene->mask() == 64);
  assert(get(second, 0) != scene);
  for (int i = 1; i < 8; ++i)
    assert(get(first, i) == get(second, i));
  assert(get(first, 6) == get(first, 7));
  assert(get(first, -1) == get(first, 8));
  assert(get(first, 1) != get(first, -1));
  assert(get(first, 1) != get(first, 2));
  auto *preset = get(first, 4, &other);
  assert(preset->shouldSave(123, nullptr, &other));
  assert(!preset->shouldSave(123, nullptr, nullptr));
  assert(get(second, 4, nullptr) == preset);
  assert(preset->shouldSave(123, nullptr, nullptr));
  assert(!preset->shouldSave(123, nullptr, &other));
  assert(!preset->shouldLoad(Component::kTypeID, "eq", nullptr));
  settings.getParameterByTag(46)->setValue(1, false);
  assert(preset->shouldLoad(Component::kTypeID, "eq", nullptr));
  Component secondSettings;
  for (auto &descriptor : descriptors)
    secondSettings.addParameters(&descriptor, 1);
  MixerComponentBase secondBase;
  secondBase.sceneSettings = &secondSettings;
  second.bindFilterState(secondBase);
  assert(get(second, 4) == preset);
  assert(preset->shouldLoad(Component::kTypeID, "eq", nullptr));
  secondSettings.getParameterByTag(46)->setValue(0, false);
  assert(preset->shouldLoad(Component::kTypeID, "eq", nullptr));
  settings.getParameterByTag(46)->setValue(0, false);
  assert(!preset->shouldLoad(Component::kTypeID, "eq", nullptr));
  std::cout << "selector identity, guard retry, live controls, refresh and "
               "null rebinding passed\n";
}
