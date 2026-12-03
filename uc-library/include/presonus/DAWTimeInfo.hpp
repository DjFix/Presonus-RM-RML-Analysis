#pragma once

#include "core/public/corestringbuffer.h"
#include "presonus/IDAWTimeInfo.hpp"
#include "presonus/IDAWTimeInfoFactory.hpp"
#include <array>
#include <cstdint>
#include <memory>

namespace Core::Portable {
class Parameter;
}

namespace Presonus {
class DAWClientComponent;
namespace UC {
class MessageAttributes;
struct TimeCodeEvent;
} // namespace UC

// Portable source port with a real owned default lifecycle and retained
// borrowed-state adapters. This does not establish the original class layout
// or unencoded return types. A borrowed byte-state caller supplies at least
// 309 readable bytes representing the observed ARM state.
class DAWTimeInfo : public IDAWTimeInfo {
public:
  DAWTimeInfo();
  ~DAWTimeInfo() override;
  DAWTimeInfo(const DAWTimeInfo &) = delete;
  DAWTimeInfo &operator=(const DAWTimeInfo &) = delete;
  class Factory : public IDAWTimeInfoFactory {
  public:
    DAWTimeInfo *createTimeInfo() override;
  };
  class FormatTable {
  public:
    static void printTimeCode(Core::CStringBuffer<32> &, int, int *, int, bool);
  };
  void makeTimeCodeString(Core::CStringBuffer<32> &, double) const;
  explicit DAWTimeInfo(const std::uint8_t *borrowedState) noexcept
      : borrowedState_(borrowedState) {}

  // Independent borrowed 24-byte record adapters. Counts and storage must
  // describe readable records; these are not original ARM class layouts.
  class TimeSignatureMap {
  public:
    // Typed portable items; not recovered original declarations or ARM layout.
    struct Item {
      double ppq = 0;
      std::int32_t numerator = 4, denominator = 4, bar = 0;
    };
    TimeSignatureMap();
    // Copies (including rvalues) share immutable storage and retain their
    // views.
    TimeSignatureMap(const TimeSignatureMap &) = default;
    TimeSignatureMap &operator=(const TimeSignatureMap &) = default;
    // Independent transactional source-port construction support. Input must
    // contain sorted records required by the existing search algorithms.
    void replaceOwnedItems(const Item *, int count);
    int ownedCapacity() const noexcept;
    int allocationDelta() const noexcept;
    int itemCount() const noexcept { return count_; }
    TimeSignatureMap(const std::uint8_t *records, int count) noexcept
        : records_(records), count_(count) {}
    // Pointer-valued native behavior; original return declaration unresolved.
    const std::uint8_t *findItem(double) const;
    const std::uint8_t *findItemByBar(int) const;

  private:
    struct OwnedStorage;
    std::shared_ptr<const OwnedStorage> owned_;
    const std::uint8_t *records_ = nullptr;
    int count_ = 0;
  };
  class TempoMap {
  public:
    // Typed portable items; not recovered original declarations or ARM layout.
    struct Item {
      double ppq = 0, secondsPerPpq = 0.5, seconds = 0;
    };
    TempoMap();
    // Copies (including rvalues) share immutable storage and retain their
    // views.
    TempoMap(const TempoMap &) = default;
    TempoMap &operator=(const TempoMap &) = default;
    // Independent transactional source-port construction support. Input must
    // contain sorted records required by the existing search algorithms.
    void replaceOwnedItems(const Item *, int count);
    int ownedCapacity() const noexcept;
    int allocationDelta() const noexcept;
    int itemCount() const noexcept { return count_; }
    TempoMap(const std::uint8_t *records, int count) noexcept
        : records_(records), count_(count) {}
    const std::uint8_t *findItem(double) const;
    double secondsToPpq(double) const;

  private:
    struct OwnedStorage;
    std::shared_ptr<const OwnedStorage> owned_;
    const std::uint8_t *records_ = nullptr;
    int count_ = 0;
  };

  // unsigned int preserves the full zero-extended ARM r0 observation; the
  // original source return declaration remains unresolved.
  unsigned int isMusicalDisplay() const;

  // Independent mutable source-port state; no original layout/ownership claim.
  struct TimeString {
    std::array<char, 32> clockText{};
    std::array<std::int32_t, 4> clockValues{};
    std::array<char, 32> musicalText{};
    std::array<std::int32_t, 4> musicalValues{};
  };
  // Independent application boundary; required services never default to
  // no-ops.
  struct Services {
    struct Item {
      unsigned format;
      std::array<std::int32_t, 4> values;
    };
    virtual ~Services() = default;
    virtual void updateTempo(const UC::MessageAttributes &) = 0;
    virtual void updateSignature(const UC::MessageAttributes &) = 0;
    virtual std::array<Core::Portable::Parameter *, 3>
    parameters(DAWClientComponent &) = 0;
    virtual unsigned eventKind(const UC::TimeCodeEvent &) const = 0;
    virtual unsigned count(const UC::TimeCodeEvent &) const = 0;
    virtual Item item(const UC::TimeCodeEvent &, unsigned) const = 0;
    virtual void append(UC::TimeCodeEvent &, const Item &) = 0;
    virtual void print(std::array<char, 32> &, const Item &,
                       unsigned digits) = 0;
    virtual void locate(DAWClientComponent &, const TimeString &, bool musical,
                        bool blocked) = 0;
    virtual void locateRelative(DAWClientComponent &, int, const TimeString &,
                                bool musical, bool blocked) = 0;
  };
  struct State {
    Services *services = nullptr;
    DAWClientComponent *client = nullptr;
    bool musicalDisplay = false;
    bool milliSeconds = false;
    bool locating = false;
    const TimeSignatureMap *signatureMap = nullptr;
    const TempoMap *tempoMap = nullptr;
    std::array<Core::Portable::Parameter *, 3> parameters{};
    std::array<TimeString, 3> times{};
  };
  DAWTimeInfo(const std::uint8_t *borrowedState, State &mutableState) noexcept
      : borrowedState_(borrowedState), sourceState_(&mutableState) {}
  // Provisional pointer return; reference/pointer and original const
  // qualification are not established by the address-only native body.
  const TimeString *getLoopStartTime() const;
  const TimeString *getTransportTime() const;
  void createDeltaTimeEvent(UC::TimeCodeEvent &, int, const TimeString &);
  void updateTimeContext(const UC::MessageAttributes &);
  void init(DAWClientComponent *) override;
  void locateTransport(const TimeString &);
  void locateTransportRelative(int);
  void updateTime(const UC::TimeCodeEvent &);
  void parseTime(const UC::TimeCodeEvent &, TimeString &) const;
  void createTimeEvent(UC::TimeCodeEvent &, const TimeString &);
  void setMusicalDisplay(bool);
  void displayMilliSeconds(bool);
  void updateTimeParam(Core::Portable::Parameter *, const TimeString &);

private:
  Services &services() const;
  State &mutableState();
  // Owned source-port state has real typed maps; borrowed adapters retain
  // their caller-owned state. No ARM object layout is asserted.
  State ownedState_{};
  std::unique_ptr<TempoMap> ownedTempo_;
  std::unique_ptr<TimeSignatureMap> ownedSignature_;
  const std::uint8_t *borrowedState_ = nullptr;
  State *sourceState_ = nullptr;
};

} // namespace Presonus
