#include "presonus/mixer/DelayTimeFormatter.hpp"
#include "presonus/mixer/FilterFreqFormatter.hpp"
#include "presonus/mixer/FilterGainFormatter.hpp"
#include "presonus/mixer/PreDelayFormatter.hpp"
#include "presonus/mixer/StereoSpreadFormatter.hpp"
#include "presonus/mixer/SubDelayFormatter.hpp"
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>

extern "C" void *coreTable[] asm("_ZTVN4Core9FormatterE");
extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, std::size_t);
namespace {
void *watched;
const char *name;
unsigned unsized, sized, forwarded;
bool provider;
void inspect(void *p) {
  if (p != watched)
    std::abort();
  void *vptr;
  const char *nameWord;
  std::memcpy(&vptr, p, sizeof(vptr));
  std::memcpy(&nameWord, static_cast<char *>(p) + sizeof(void *),
              sizeof(nameWord));
  provider = vptr == coreTable + 2;
  if (nameWord != name)
    std::abort();
}
[[gnu::noinline]] void destroy(Core::Formatter *p) { delete p; }
} // namespace
extern "C" void __wrap__ZdlPv(void *p) {
  const bool tracked = p == watched && watched;
  if (tracked) {
    inspect(p);
    ++unsized;
  }
  __real__ZdlPv(p);
  if (tracked)
    ++forwarded;
}
extern "C" void __wrap__ZdlPvm(void *p, std::size_t n) {
  const bool tracked = p == watched && watched;
  if (tracked) {
    inspect(p);
    ++sized;
  }
  __real__ZdlPvm(p, n);
  if (tracked)
    ++forwarded;
}
#define DECLARE(CLASS, SYMBOL)                                                 \
  extern "C" void CLASS##D0(Presonus::Mixer::CLASS *) asm(SYMBOL)
DECLARE(PreDelayFormatter, "_ZN8Presonus5Mixer17PreDelayFormatterD0Ev");
DECLARE(SubDelayFormatter, "_ZN8Presonus5Mixer17SubDelayFormatterD0Ev");
DECLARE(DelayTimeFormatter, "_ZN8Presonus5Mixer18DelayTimeFormatterD0Ev");
DECLARE(FilterFreqFormatter, "_ZN8Presonus5Mixer19FilterFreqFormatterD0Ev");
DECLARE(FilterGainFormatter, "_ZN8Presonus5Mixer19FilterGainFormatterD0Ev");
DECLARE(StereoSpreadFormatter, "_ZN8Presonus5Mixer21StereoSpreadFormatterD0Ev");

template <class T> void exercise(const char *label, void (*exact)(T *)) {
  for (int mode = 0; mode != 2; ++mode)
    for (int i = 0; i != 3; ++i) {
      auto *p = new T;
      name = p->getName();
      watched = p;
      unsized = sized = forwarded = 0;
      provider = false;
      if (mode == 0)
        exact(p);
      else
        destroy(p);
      watched = nullptr;
      if (unsized + sized != 1 || forwarded != 1)
        std::abort();
#ifndef OPTIMIZED_PRODUCTION
      if (!provider)
        std::abort();
#endif
      std::printf("%s %d %d %u %u %u %u\n", label, mode, i, unsized, sized,
                  forwarded, unsigned(provider));
    }
}
int main() {
#define RUN(CLASS) exercise<Presonus::Mixer::CLASS>(#CLASS, CLASS##D0)
  RUN(PreDelayFormatter);
  RUN(SubDelayFormatter);
  RUN(DelayTimeFormatter);
  RUN(FilterFreqFormatter);
  RUN(FilterGainFormatter);
  RUN(StereoSpreadFormatter);
}
