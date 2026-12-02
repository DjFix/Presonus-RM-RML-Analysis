#include "presonus/surface_panel/DigitalPotControl.hpp"
#include <cerrno>
#include <cstdlib>
#include <iostream>
#include <new>
#include <sys/mman.h>
#include <unistd.h>
using Presonus::Panel::DigitalPotControl;
extern "C" void
destroyD1(DigitalPotControl *) asm("_ZN8Presonus5Panel17DigitalPotControlD1Ev");
namespace {
void *receiver = nullptr;
class Parameter final : public Core::Portable::NumericParam {
public:
  explicit Parameter(const Core::Portable::ParamInfo &info)
      : NumericParam(info) {}
  bool contains(const void *p) const {
    for (auto entry : observerList)
      if (static_cast<const void *>(entry) == p)
        return true;
    return false;
  }
};
void noWrite(void *, const std::array<std::uint8_t, 3> &) { std::abort(); }
void callback(void *p, Core::Portable::Parameter *, int mode) {
  if (mode == 73)
    ++*static_cast<int *>(p);
}
bool run(int count, bool borrowed, std::size_t page) {
  Core::Portable::ParamInfo info{};
  info.type = Core::Portable::ParamInfo::kFloat;
  info.minValue = -1;
  info.maxValue = 1;
  Parameter a(info), b(info), c(info);
  presonus::panel_binding::DigitalPotEndpoint endpoint{nullptr, noWrite};
  int callbacks = 0;
  presonus::panel_binding::DigitalPotState state{0, 6, &endpoint, &callbacks,
                                                 callback};
  receiver = mmap(nullptr, page, PROT_READ | PROT_WRITE,
                  MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  if (receiver == MAP_FAILED)
    std::abort();
  auto *control = borrowed ? new (receiver) DigitalPotControl(state)
                           : new (receiver) DigitalPotControl(6);
  if (!presonus::panel::ControlAccess::timers().isEmpty())
    return false;
  if (borrowed)
    control->paramChanged(&a, 73);
  if (count)
    control->setParameter(&a, 0);
  if (count == 3) {
    control->setAltParameter(&b);
    control->setTertiaryParameter(&c);
  }
  const void *observer = static_cast<Core::Portable::IParamObserver *>(control);
  if (a.contains(observer) != (count != 0) ||
      b.contains(observer) != (count == 3) ||
      c.contains(observer) != (count == 3))
    return false;
  destroyD1(control);
  unsigned char residency{};
  const bool mapped = mincore(receiver, page, &residency) == 0;
  // Access raw storage after lifetime completion, never the dead C++ object.
  static_cast<volatile unsigned char *>(receiver)[page - 1] = 0x5a;
  const bool pass =
      mapped && !a.contains(observer) && !b.contains(observer) &&
      !c.contains(observer) && callbacks == (borrowed ? 1 : 0) &&
      state.value == 0 && state.tag == 6 && state.endpoint == &endpoint &&
      state.context == &callbacks && state.baseParamChanged == callback &&
      presonus::panel::ControlAccess::timers().isEmpty();
  void *storage = receiver;
  receiver = nullptr;
  return munmap(storage, page) == 0 && pass;
}
} // namespace
void operator delete(void *p) noexcept {
  if (p && p == receiver)
    std::abort();
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept {
  if (p && p == receiver)
    std::abort();
  std::free(p);
}
int main() {
  const long page = sysconf(_SC_PAGESIZE);
  if (page <= 0 || sizeof(DigitalPotControl) > static_cast<unsigned long>(page))
    return 1;
  for (bool borrowed : {false, true})
    for (int count : {0, 1, 3}) {
      if (!run(count, borrowed, static_cast<std::size_t>(page)))
        return 2;
      std::cout << (borrowed ? "borrowed" : "owned") << ' ' << count
                << " observers removed, receiver retained\n";
    }
}
