#include "presonus/MeterManager.hpp"
#include <stdexcept>
namespace Presonus {
MeterManagerBase::MeterManagerBase(presonus::meter::OwnedRostersTag,
                                   presonus::meter::Environment *environment,
                                   UC::INetworkManager &network)
    : MeterManagerBase(environment, network) {
  ownedRosters_ = std::make_unique<presonus::meter::ManagerRosters>();
}
MeterManagerBase::~MeterManagerBase() {
  if (ownedRosters_) {
    deleteAll(ownedRosters_->primary);
    deleteAll(ownedRosters_->sections);
    ownedRosters_.reset();
  }
}
presonus::meter::ManagerRosters &MeterManagerBase::sourcePortOwnedRosters() {
  if (!ownedRosters_)
    throw std::logic_error("meter base does not own rosters");
  return *ownedRosters_;
}
MeterMaid *MeterManagerBase::getSourcePortMeterMaid(int index, int selector,
                                                    int kind) {
  if (index < 0 ||
      !(selector == 0 || selector == 1 || (selector >= 4 && selector <= 8)))
    throw std::invalid_argument("outside base owned meter selection domain");
  if ((selector == 0 || selector == 1) && kind == 1)
    throw std::invalid_argument("secondary roster belongs to derived manager");
  return MeterManager::sourcePortGetMeterMaid(sourcePortOwnedRosters(), index,
                                              selector, kind);
}
} // namespace Presonus
