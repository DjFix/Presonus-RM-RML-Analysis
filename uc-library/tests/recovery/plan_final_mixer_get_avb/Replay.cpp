#include "presonus/avb/AvbComponent.hpp"
#include <iostream>
#include <stdexcept>
using namespace presonus::avb;
class NoServiceCalls final : public ListenerServices {
  [[noreturn]] static void unexpected() {
    throw std::logic_error("unexpected AVB service call");
  }
  Listener *addListener(unsigned long long, unsigned short,
                        unsigned char) override {
    unexpected();
  }
  void removeListener(Listener *) override { unexpected(); }
  void setAudioClockToListener(Listener *) override { unexpected(); }
  void configureStaticTalkerStreams() override { unexpected(); }
  void routeLinkSlotsFromAvb() override { unexpected(); }
  void sendRoutingPacket(const RoutingPacket &) override { unexpected(); }
};
#include "presonus/mixer/MixerComponentBase.hpp"
int main() {
  Core::Portable::Component graph("test");
  Presonus::Mixer::MixerComponentBase mixer;
  mixer.childLookupParameters = &graph;
  if (mixer.getAvb() != nullptr)
    return 1;
  std::cout << "absent\n";
  Core::Portable::Component wrong("avb");
  graph.addChild(&wrong);
  auto *wrongResult = mixer.getAvb();
  graph.removeChild(&wrong);
  if (wrongResult != nullptr)
    return 2;
  std::cout << "wrong-type\n";
  NoServiceCalls services;
  ListenerState state;
  Presonus::AVB::AvbComponent expected(state, services);
  expected.setName("avb");
  graph.addChild(&expected);
  auto *match = mixer.getAvb();
  graph.removeChild(&expected);
  if (match != &expected || graph.countChildren())
    return 3;
  std::cout << "match\n";
}
