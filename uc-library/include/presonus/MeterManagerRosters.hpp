#pragma once
#include "core/public/corevector.h"
namespace Presonus {
class MeterMaid;
}
namespace presonus::meter {
struct OwnedRostersTag {};
struct ManagerRosters {
  Core::Vector<Presonus::MeterMaid *> primary, sections, secondary;
  int word1564 = 0, word156c = 0, word1570 = 0, word1574 = 0, word1578 = 0;
  ManagerRosters() = default;
  ManagerRosters(const ManagerRosters &) = delete;
  ManagerRosters &operator=(const ManagerRosters &) = delete;
  ~ManagerRosters();
};
} // namespace presonus::meter
