#pragma once
namespace Presonus {
class IDAWTimeInfo;
// One original factory slot; no virtual destructor is established or added.
// Pointer return qualification is a portable declaration, not original ABI.
class IDAWTimeInfoFactory {
public:
  virtual IDAWTimeInfo *createTimeInfo() = 0;
};
} // namespace Presonus
