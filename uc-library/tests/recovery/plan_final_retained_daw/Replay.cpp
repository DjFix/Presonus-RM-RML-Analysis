#include "presonus/DAWTimeInfo.hpp"
#include <cstdlib>
#include <iostream>
#include <new>
#include <string>
namespace {
int failAt = 0, allocationPosition = 0, live = 0;
bool tracking = false, targetDeleted = false;
void *tempoArray = nullptr, *signatureArray = nullptr;
int deletionOrder = 0;
bool wrongOrder = false;
void *target = nullptr;
} // namespace
void *operator new(std::size_t size) {
  if (tracking && ++allocationPosition == failAt)
    throw std::bad_alloc();
  void *p = std::malloc(size ? size : 1);
  if (!p)
    throw std::bad_alloc();
  if (tracking) {
    ++live;
    if (size == 64 * sizeof(Presonus::DAWTimeInfo::TempoMap::Item))
      tempoArray = p;
    if (size == 16 * sizeof(Presonus::DAWTimeInfo::TimeSignatureMap::Item))
      signatureArray = p;
  }
  return p;
}
void operator delete(void *p) noexcept {
  if (p == target && p)
    targetDeleted = true;
  if (tracking && p == tempoArray && p) {
    if (++deletionOrder != 1)
      wrongOrder = true;
  }
  if (tracking && p == signatureArray && p) {
    if (++deletionOrder != 2)
      wrongOrder = true;
  }
  if (tracking && p)
    --live;
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
int main(int argc, char **argv) {
  using T = Presonus::DAWTimeInfo;
  if (argc > 1 && std::string(argv[1]) == "lifecycle") {
    T::Factory factory;
    tracking = true;
    target = factory.createTimeInfo();
    auto *obj = static_cast<T *>(target);
    if (obj->isMusicalDisplay() != 0)
      return 2;
    auto *time = obj->getTransportTime();
    for (auto v : time->clockValues)
      if (v)
        return 3;
    for (auto v : time->musicalValues)
      if (v)
        return 4;
    if (time->clockText[0] || time->musicalText[0])
      return 5;
    Core::CStringBuffer<32> text;
    obj->makeTimeCodeString(text, 0);
    if (std::string(text.str()) != "00:00:00.000")
      return 6;
    delete obj;
    if (!targetDeleted || live || wrongOrder || deletionOrder != 2)
      return 7;
    const int total = allocationPosition;
    tracking = false;
    target = nullptr;
    for (int position = 1; position <= total; ++position) {
      allocationPosition = 0;
      failAt = position;
      live = 0;
      tempoArray = signatureArray = nullptr;
      deletionOrder = 0;
      tracking = true;
      bool failed = false;
      try {
        delete factory.createTimeInfo();
      } catch (const std::bad_alloc &) {
        failed = true;
      }
      tracking = false;
      if (!failed || live)
        return 8;
    }
    std::cout << "actual factory/delete; " << total
              << " independently injected host allocation failure positions; "
                 "no live allocations\n";
    return 0;
  }
  std::string kind;
  while (std::cin >> kind) {
    Core::CStringBuffer<32> text;
    if (kind == "format") {
      int format, count, negative, values[4];
      std::cin >> format >> count >> negative;
      for (auto &v : values)
        std::cin >> v;
      T::FormatTable::printTimeCode(text, format, values, count, negative);
    } else {
      double seconds;
      int musical, millis, nt, ns;
      std::cin >> seconds >> musical >> millis >> nt >> ns;
      T::TempoMap tempo;
      T::TimeSignatureMap signature;
      T::TempoMap::Item ti[8];
      T::TimeSignatureMap::Item si[8];
      if (nt > 8 || ns > 8)
        return 9;
      for (int i = 0; i < nt; ++i)
        std::cin >> ti[i].ppq >> ti[i].secondsPerPpq >> ti[i].seconds;
      for (int i = 0; i < ns; ++i)
        std::cin >> si[i].ppq >> si[i].numerator >> si[i].denominator >>
            si[i].bar;
      tempo.replaceOwnedItems(ti, nt);
      signature.replaceOwnedItems(si, ns);
      T::State state;
      state.musicalDisplay = musical;
      state.milliSeconds = millis;
      state.tempoMap = &tempo;
      state.signatureMap = &signature;
      T obj(nullptr, state);
      obj.makeTimeCodeString(text, seconds);
    }
    std::cout << text.str() << '\n';
  }
}
