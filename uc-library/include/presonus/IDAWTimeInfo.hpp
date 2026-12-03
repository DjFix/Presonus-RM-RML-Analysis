#pragma once
#include <array>
#include <cstdint>
#include <stdexcept>

namespace presonus::dawtime {
// Independent borrowed source-port observation state. This is not an original
// object layout or host vtable. The identity is an ELF-specific opaque token.
struct DispatchState {
  std::uint32_t identity;
  std::array<std::uint8_t, 508> unchanged;
};
} // namespace presonus::dawtime
// Partial source-port interfaces. Original full virtual interface and layout
// remain unresolved. Pointer return const qualification is provisional.
namespace Presonus {
class DAWClientComponent;
class IDAWTimeInfo {
public:
  // State must outlive this object, so the destructor's dispatch reset remains
  // observable without reading an object after its C++ lifetime has ended.
  explicit IDAWTimeInfo(presonus::dawtime::DispatchState &state) noexcept
      : dispatchState_(state) {}
  virtual ~IDAWTimeInfo();
  // Original init slot established; void remains provisional. Existing direct
  // borrowed interface construction is retained as a partial source adapter.
  virtual void init(DAWClientComponent *) {
    throw std::logic_error("IDAWTimeInfo partial borrowed adapter has no init");
  }

protected:
  // Independent owned observation state for a derived source-port lifecycle.
  // Existing required borrowed-reference construction remains unchanged.
  IDAWTimeInfo() noexcept : dispatchState_(ownedDispatchState_) {}

private:
  presonus::dawtime::DispatchState ownedDispatchState_{};
  presonus::dawtime::DispatchState &dispatchState_;
};
} // namespace Presonus
