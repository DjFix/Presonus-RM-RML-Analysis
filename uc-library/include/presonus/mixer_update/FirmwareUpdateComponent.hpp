#pragma once
#include "core/portable/corecomponent.h"
#include "core/portable/coreworker.h"
#include "presonus/uc/firmware_update_listener.hpp"
#include <memory>
namespace presonus::mixer_update {
struct CallbackSourcePort {};
} // namespace presonus::mixer_update
namespace Presonus::Mixer {
// Partial source port only. Independent construction, no original
// layout/lifecycle.
class FirmwareUpdateComponent : public Core::Portable::Component {
public:
  FirmwareUpdateComponent(presonus::mixer_update::CallbackSourcePort,
                          const Core::Portable::ParamInfo *, int,
                          Core::Portable::Parameter *,
                          UC::IFirmwareUpdateListener *);
  ~FirmwareUpdateComponent() override;
  // Independent source-port worker access; tasks are owned by the real CCL
  // worker and must never perform device/update operations during validation.
  Core::Portable::BackgroundWorker &sourcePortWorker() { return *worker_; }
  // Original ordinary return types remain unencoded; void is provisional.
  void setText(const char *, const char *);
  void onProgress(const char *, const char *, float);
  void dismissAlert();
  void doAlert(const char *, const char *, const char *);

private:
  // Native construction allocates BackgroundWorker and teardown terminates it
  // before virtual deletion. Host ownership is independent of ARM layout.
  std::unique_ptr<Core::Portable::BackgroundWorker> worker_;
  Core::Portable::Parameter *progressParameter;
  UC::IFirmwareUpdateListener *progressListener;
};
} // namespace Presonus::Mixer
