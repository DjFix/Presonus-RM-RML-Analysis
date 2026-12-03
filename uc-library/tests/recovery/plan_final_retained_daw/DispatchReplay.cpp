#include "presonus/IDAWTimeInfo.hpp"
#include <array>
#include <cstdint>
int main() {
  presonus::dawtime::DispatchState state{};
  state.identity = 0x12345678;
  state.unchanged.fill(0xa5);
  {
    Presonus::IDAWTimeInfo object(state);
    if (state.identity != 0x12345678)
      return 1;
  }
  if (state.identity != 1691928)
    return 2;
  for (auto byte : state.unchanged)
    if (byte != 0xa5)
      return 3;
}
