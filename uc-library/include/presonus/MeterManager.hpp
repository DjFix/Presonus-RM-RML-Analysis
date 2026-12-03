#pragma once
#include "core/public/coreproperty.h"
#include "presonus/MeterMaid.hpp"
#include "presonus/MeterManagerBase.hpp"
namespace presonus::meter {
struct ManagerSourcePortTag {};

} // namespace presonus::meter
namespace Presonus {
// Independent tagged state integration; no original constructor or layout
// claim.
class MeterManager : public MeterManagerBase {
public:
  MeterManager(presonus::meter::ManagerSourcePortTag,
               presonus::meter::Environment *environment,
               UC::INetworkManager &network,
               presonus::meter::ManagerRosters &rosters)
      : MeterManagerBase(environment, network), rosters_(rosters) {}
  MeterManager(presonus::meter::OwnedRostersTag, presonus::meter::Environment *,
               UC::INetworkManager &);
  ~MeterManager() override;
  MeterMaid *getMeterMaid(int index, int selector, int kind);
  // Independent shared source-port implementation; original method above
  // remains the real production entry and delegates here without behavior
  // change.
  static MeterMaid *sourcePortGetMeterMaid(presonus::meter::ManagerRosters &,
                                           int index, int selector, int kind);
  void getProperty(Core::Property &);
  void release();

private:
  presonus::meter::ManagerRosters &rosters_;
  bool ownsRosters_ = false;
};
} // namespace Presonus
