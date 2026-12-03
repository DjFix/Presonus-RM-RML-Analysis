#include "presonus/MeterManager.hpp"
namespace presonus::meter {
ManagerRosters::~ManagerRosters() {
  for (auto *roster : {&primary, &sections, &secondary}) {
    for (int i = 0; i < roster->count(); ++i)
      delete roster->at(i);
    roster->removeAll();
  }
}
} // namespace presonus::meter
namespace Presonus {
void MeterManager::getProperty(Core::Property &) {}
void MeterManager::release() {}
MeterManager::MeterManager(presonus::meter::OwnedRostersTag tag,
                           presonus::meter::Environment *environment,
                           UC::INetworkManager &network)
    : MeterManagerBase(tag, environment, network),
      rosters_(sourcePortOwnedRosters()), ownsRosters_(true) {}
MeterManager::~MeterManager() {
  if (ownsRosters_) {
    // Native derived secondary roster precedes base primary/section cleanup.
    deleteAll(rosters_.secondary);
  }
}
MeterMaid *MeterManager::getMeterMaid(int index, int selector, int kind) {
  return sourcePortGetMeterMaid(rosters_, index, selector, kind);
}
MeterMaid *
MeterManager::sourcePortGetMeterMaid(presonus::meter::ManagerRosters &rosters,
                                     int index, int selector, int kind) {
  auto *roster = &rosters.primary;
  switch (selector) {
  case 0:
    break;
  case 1:
    index = index * 2 + rosters.word1564;
    break;
  case 4:
    roster = &rosters.sections;
    break;
  case 5:
    roster = &rosters.sections;
    index += rosters.word156c;
    break;
  case 6:
    roster = &rosters.sections;
    index += rosters.word156c + rosters.word1570;
    break;
  case 7:
    roster = &rosters.sections;
    index += rosters.word156c + rosters.word1570 + rosters.word1574 +
             (kind == 4 ? 1 : 0);
    break;
  case 8:
    roster = &rosters.sections;
    index += rosters.word156c + rosters.word1570 + rosters.word1574 +
             rosters.word1578;
    break;
  default:
    index = -1;
    break;
  }
  if (roster == &rosters.primary && kind == 1)
    roster = &rosters.secondary;
  MeterMaid *result = index < roster->count() ? roster->at(index) : nullptr;
  if (!result) {
    result = new MeterMaid;
    roster->add(result);
  }
  if (roster == &rosters.primary && kind == 3)
    result->state_.mode = true;
  return result;
}
} // namespace Presonus
