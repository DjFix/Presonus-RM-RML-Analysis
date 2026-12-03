#include "presonus/DAWTimeInfo.hpp"
#include <cstring>
namespace Presonus {
DAWTimeInfo::DAWTimeInfo() : sourceState_(&ownedState_) {
  // Existing array representation is retained for the event boundary.
  // Initialize all six text views with the actual pinned provider's empty
  // string buffers.
  for (auto &time : ownedState_.times) {
    Core::CStringBuffer<32> clock, musical;
    std::memcpy(time.clockText.data(), clock.str(), 1);
    std::memcpy(time.musicalText.data(), musical.str(), 1);
  }
  ownedState_.musicalDisplay = false;
  ownedState_.locating = true;
  ownedState_.milliSeconds = true;
  ownedTempo_ = std::make_unique<TempoMap>();
  ownedSignature_ = std::make_unique<TimeSignatureMap>();
  ownedState_.tempoMap = ownedTempo_.get();
  ownedState_.signatureMap = ownedSignature_.get();
}
DAWTimeInfo::~DAWTimeInfo() {
  // Native normal deletion order is tempo then signature. These actual map
  // objects release their CCL Vector storage; the host deleting destructor
  // performs real deallocation. Host RAII also cleans up a completed tempo map
  // if signature construction throws: original unwinder equivalence unclaimed.
  ownedTempo_.reset();
  ownedSignature_.reset();
}
DAWTimeInfo *DAWTimeInfo::Factory::createTimeInfo() { return new DAWTimeInfo; }
} // namespace Presonus
