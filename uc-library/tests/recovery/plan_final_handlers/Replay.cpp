#include "presonus/surface/sl_mixer_encoder.hpp"
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <new>
static void *watched = nullptr;
static unsigned frees = 0;
void operator delete(void *p) noexcept {
  if (p == watched)
    ++frees;
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
class Handler final : public Presonus::MixerAssignmentHandler {
public:
  const char *getName() const override { return "test"; }
  void updateConnections() override {}
  void onMappingParamChanged(Core::Portable::Parameter *) override {}
  bool getParamFocusInfo(FocusInfo &, Core::Portable::Parameter *) override {
    return false;
  }
};
extern "C" void *
assignmentCast(Presonus::AssignmentHandler *,
               int) asm("_ZN8Presonus17AssignmentHandler6castToEi");
extern "C" void *
mixerCast(Presonus::MixerAssignmentHandler *,
          int) asm("_ZN8Presonus22MixerAssignmentHandler6castToEi");
extern "C" void assignmentD1(Presonus::AssignmentHandler *) asm(
    "_ZN8Presonus17AssignmentHandlerD1Ev");
extern "C" void mixerD1(Presonus::MixerAssignmentHandler *) asm(
    "_ZN8Presonus22MixerAssignmentHandlerD1Ev");
int main(int argc, char **argv) {
  assert(argc == 2);
  std::ifstream input(argv[1]);
  std::uint32_t tag;
  int a, m;
  unsigned count = 0;
  Handler handler;
  while (input >> tag >> a >> m) {
    auto *base = static_cast<Presonus::AssignmentHandler *>(&handler);
    assert(assignmentCast(base, static_cast<int>(tag)) == (a ? base : nullptr));
    assert((mixerCast(&handler, static_cast<int>(tag)) == &handler) ==
           (m != 0));
    ++count;
  }
  assert(count > 400);
  for (unsigned pattern = 0; pattern != 256; ++pattern) {
    for (bool mixer : {false, true}) {
      struct Storage {
        alignas(Handler) unsigned char object[sizeof(Handler)];
        std::array<unsigned char, 508> tail;
      } storage{};
      storage.tail.fill(static_cast<unsigned char>(pattern));
      auto *h = new (storage.object) Handler;
      watched = h;
      frees = 0;
      if (mixer)
        mixerD1(h);
      else
        assignmentD1(h);
      assert(frees == 0);
      for (auto v : storage.tail)
        assert(v == pattern);
      watched = nullptr;
    }
  }
  std::printf("%u native-derived tag cases per exact cast; 256 per exact D1, "
              "no self free, external tail preserved\n",
              count);
}
