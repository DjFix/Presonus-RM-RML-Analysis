#include "presonus/IDAWDialogHandler.hpp"
#include <cstdio>
#include <cstring>
#include <type_traits>
using Menu = Presonus::IDAWDialogHandler::DialogMenu;
// Test-only ABI entry declarations, never recovered public C++ declarations.
extern "C" void
ctor1(void *) asm("_ZN8Presonus17IDAWDialogHandler10DialogMenuC1Ev");
extern "C" void
ctor2(void *) asm("_ZN8Presonus17IDAWDialogHandler10DialogMenuC2Ev");
int main() {
  for (int variant = 1; variant <= 2; ++variant) {
    for (unsigned prefill : {0x55u, 0xAAu}) {
      alignas(Menu) unsigned char storage[sizeof(Menu)];
      std::memset(storage, prefill, sizeof(storage));
      if (variant == 1)
        ctor1(storage);
      else
        ctor2(storage);
      auto *menu = reinterpret_cast<Menu *>(storage);
      const auto &v = menu->sourcePortChildren();
      if (menu->sourcePortTitle() != nullptr ||
          menu->sourcePortName() != nullptr ||
          menu->sourcePortCategory() != nullptr ||
          menu->sourcePortDepth() != 0 || v.count() != 0 ||
          v.getCapacity() != 0 || v.getDelta() != 5 || v.getItems() != nullptr)
        return 1;
      std::printf("C%d prefill=%u null_fields=3 depth=0 count=0 capacity=0 "
                  "delta=5 storage_null=1\n",
                  variant, prefill);
      menu->~Menu();
    }
  }
}
