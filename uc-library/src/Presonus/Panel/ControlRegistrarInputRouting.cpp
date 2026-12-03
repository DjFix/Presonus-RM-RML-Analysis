#include "presonus/panel/encoder_control.hpp"
#include "presonus/panel/pot_fader_control.hpp"
#include "presonus/panel/registrar_input_binding.hpp"
#include <cassert>
namespace Presonus::Panel {
void ControlRegistrar::handleEncoder(int index, int value) {
  assert(input_ && input_->mapGroup);
  EncoderControl *typed = nullptr;
  const int groupId = input_->mapGroup(input_->context, 1);
  if (groupId >= 0) {
    auto *group = findGroup(groupId);
    assert(group); // Original nonnegative-map domain requires a valid group.
    if (auto *control = group->byTag(index))
      typed = static_cast<EncoderControl *>(control->castTo(0x456e6343));
    if (typed)
      typed->receiveValue(value);
  }
  const auto count = input_->delegateCount;
  auto **const delegates = input_->delegates;
  assert(delegates || count == 0);
  for (std::uint32_t i = 0; i < count; ++i)
    input_->encoderChanged(delegates[i], *this, index, value, typed);
}
void ControlRegistrar::handlePot(int index, int value) {
  assert(input_ && input_->mapGroup);
  PotControl *typed = nullptr;
  const int groupId = input_->mapGroup(input_->context, 2);
  if (groupId >= 0) {
    auto *group = findGroup(groupId);
    assert(group);
    if (auto *control = group->byTag(index))
      typed = static_cast<PotControl *>(control->castTo(0x506f7443));
    if (typed)
      typed->receiveValue(value);
  }
  const auto count = input_->delegateCount;
  auto **const delegates = input_->delegates;
  assert(delegates || count == 0);
  for (std::uint32_t i = 0; i < count; ++i)
    input_->potChanged(delegates[i], *this, index, value, typed);
}
void ControlRegistrar::handleFaderStatus(int index, unsigned char status) {
  assert(input_ && input_->mapGroup);
  FaderControl *typed = nullptr;
  const int groupId = input_->mapGroup(input_->context, 0);
  if (groupId >= 0) {
    auto *group = findGroup(groupId);
    assert(group);
    if (auto *control = group->byTag(index))
      typed = static_cast<FaderControl *>(control->castTo(0x46616443));
    if (typed)
      typed->handleTouch(status == 0);
  }
  const auto count = input_->delegateCount;
  auto **const delegates = input_->delegates;
  assert(delegates || count == 0);
  for (std::uint32_t i = 0; i < count; ++i)
    input_->faderStatusChanged(delegates[i], *this, index, status, typed);
}
} // namespace Presonus::Panel
