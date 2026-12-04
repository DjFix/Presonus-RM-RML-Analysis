#pragma once
#include "core/network/corenetwork.h"
#include "core/portable/corecomponent.h"
#include "core/portable/gui/corelistview.h"
#include "core/portable/gui/coreviewcontroller.h"
#include "presonus/delay_timer.hpp"
#include <memory>
namespace Presonus {
class WIFIManager;
class PageComponent;
namespace Surface {
class MidiMixerHandler;
}
namespace UC {
class NetworkItem;
class NetworkClientManager;
} // namespace UC
} // namespace Presonus
namespace Core::Portable {
class SettingFile;
}
namespace presonus::surface {
// Independent application boundaries. Opaque app objects and original returns,
// fields and inheritance are deliberately not declared from ELF mangling.
class SurfaceNetworkDependencies {
public:
  virtual ~SurfaceNetworkDependencies() = default;
  virtual int kind(const Presonus::UC::NetworkItem &) const = 0;
  virtual Presonus::UC::NetworkItem *
  associatedItem(const Presonus::UC::NetworkItem &) const = 0;
  virtual void title(const Presonus::UC::NetworkItem &,
                     Core::CStringBuffer<128> &) const = 0;
  virtual const char *host(const Presonus::UC::NetworkItem &) const = 0;
  virtual int mappingCount() const = 0;
  virtual const char *mappingName(int) const = 0;
  virtual int targetType() const = 0;
  virtual bool stored(const char *, Presonus::UC::NetworkItem *) const = 0;
  virtual void acquire(Presonus::UC::NetworkItem *) = 0;
  virtual void release(Presonus::UC::NetworkItem *, bool) = 0;
  virtual void *component(Presonus::UC::NetworkItem *) = 0;
  virtual void *mixerCast(void *) = 0;
  virtual void *dawCast(void *) = 0;
  virtual void setMixer(void *) = 0;
  virtual void setDAW(void *) = 0;
  virtual void setTransport(void *) = 0;
  virtual void itemInfo(int, Presonus::UC::NetworkItem *) = 0;
  virtual void storeSelected(const char *, Presonus::UC::NetworkItem *,
                             int) = 0;
  virtual void setNetworkRoot(Core::Portable::Component *) = 0;
  virtual void selectModelItem(Presonus::UC::NetworkItem *) = 0;
  virtual int wiredAssignMode() const = 0;
  virtual void configureNetwork(const char *) = 0;
  virtual void resumeAdaptors() = 0;
  virtual void enableNetwork(bool) = 0;
  virtual void setupLocalIP() = 0;
};
// Real CCL-backed default. Tests can supply offline address observations.
class SurfaceNetworkProvider {
public:
  virtual ~SurfaceNetworkProvider() = default;
  virtual int localAddresses(Core::Sockets::IPAddress *, int) const;
  virtual bool parseAddress(Core::Sockets::SocketAddress &, const char *) const;
};
struct SurfaceNetworkState {
  Core::Portable::Component &parameters;
  SurfaceNetworkDependencies &dependencies;
  SurfaceNetworkProvider &network;
  Presonus::DelayTimer &timer;
  Core::Vector<Presonus::UC::NetworkItem *> mixers, daws;
  Presonus::UC::NetworkItem *selectedMixer = nullptr;
  Presonus::UC::NetworkItem *selectedDAW = nullptr;
  int selectedMidiMapping = -1;
  Core::Portable::ListViewModel *model = nullptr;
  bool adaptorConfigPending = false;
  // Independent borrowed source-port inputs, not recovered native fields.
  // nullptr settings selects the real CCL singleton; section must remain live.
  Core::Portable::SettingFile *settings = nullptr;
  const char *settingsSection = "networksetup";
  Presonus::Surface::MidiMixerHandler *midiHandler = nullptr;
  // Borrowed actual page visibility adapter; independent source-port field.
  const Presonus::PageComponent *page = nullptr;
};
} // namespace presonus::surface
namespace Presonus::Surface {
// Intentional portable composition using upstream Component implementation.
// No original object layout/inheritance/ordinary-return or ARM ABI claim.
class NetworkSetupComponent
    : public Core::Portable::Component,
      public Core::Portable::ComponentViewController<NetworkSetupComponent> {
public:
  explicit NetworkSetupComponent(presonus::surface::SurfaceNetworkState &state);
  // Independent owned construction; not the original (const char *, int).
  NetworkSetupComponent(
      Core::Portable::Component &parameters,
      presonus::surface::SurfaceNetworkDependencies &dependencies,
      presonus::surface::SurfaceNetworkProvider &network,
      UC::NetworkClientManager &manager, WIFIManager &wifi);
  ~NetworkSetupComponent() override;
  NetworkSetupComponent(const NetworkSetupComponent &) = delete;
  NetworkSetupComponent &operator=(const NetworkSetupComponent &) = delete;
  // Actual CCL mixin replaces the historical PageComponent template. These
  // return types and multiple inheritance describe this source port only.
  void *castTo(Core::Portable::ITypedObject::TypeID id) override;
  Core::Portable::Parameter *findParameter(const char *) const override;
  Core::Portable::View *createView(const char *) override;
  void *getObjectForView(const char *, const char *) override;
  // Portable provider-backed nested model. Original inheritance/state/returns
  // remain unresolved. selectedItem is non-owning userData identity.
  class ListModel : public Core::Portable::ListViewModel {
  public:
    explicit ListModel(NetworkSetupComponent *owner = nullptr)
        : owner_(owner) {}
    // Source-port adaptation: CCL scrolling must query our selection state.
    bool isSelectionHandler() const override { return true; }
    bool isItemSelected(int) const override;
    // Ordinary wheel return is provisional; CCL has no model wheel override.
    // Stable attached collection and synchronous callbacks are required.
    void onWheelInput(const Core::Portable::WheelEvent &);
    void selectListItem(int, bool, Core::Portable::ListView *, int) override;
    void setSelected(UC::NetworkItem *);
    void setSelectedItem(void *item) { selectedItem_ = item; }

  private:
    NetworkSetupComponent *owner_; // borrowed, native owner association
    void *selectedItem_ = nullptr;
  };
  void syncListParam(int, const Core::Vector<UC::NetworkItem *> &,
                     UC::NetworkItem *) const;
  void onNetworkItemAdded(UC::NetworkItem *);
  void selectMixer(UC::NetworkItem *, int);
  void selectDAW(UC::NetworkItem *, int);
  void setupListModel();
  // Original callback/helper names; void returns remain portable choices.
  void networkChanged(const Presonus::WIFIManager &);
  void setupLocalIP(); // requires a live real page visibility binding
  void adaptorConfigChanged(const Presonus::WIFIManager &);
  void onIdle() override;
  void onNetworkShutdown();
  void onNetworkItemRemoved(UC::NetworkItem *);
  void setupNetworkInfo();
  bool isSlaveItem(const UC::NetworkItem *) const;
  // Explicit source-port returns. Original ordinary declarations remain
  // pending.
  void loadSettings(); // requires a live midiHandler and tag7 ListParam
  void storeSelected(const char *, int, int);
  // Original pointer overload identities; provisional source-port returns.
  // isStoredItem requires a live item when the saved string is nonempty.
  void storeSelected(const char *, UC::NetworkItem *, int);
  bool isStoredItem(const char *, UC::NetworkItem *) const;
  bool isStoredItem(const char *, int) const;
  Core::Portable::Parameter *getSelectedMixerParam();
  int getTargetType()
      const; // requires tag30 and finite int-representable value
  int getWiredNetworkAssignMode() const;

  // Original callback slot. The portable void return is provisional.
  void onNetworkItemAcquired(UC::NetworkItem *);
  void onNetworkItemReleased(UC::NetworkItem *);
  virtual void onServerChanged(UC::NetworkItem *);

private:
  friend struct NetworkLifecycleProbe;
  class SubscriptionBridge;
  std::unique_ptr<Presonus::DelayTimer> ownedTimer_;
  std::unique_ptr<presonus::surface::SurfaceNetworkState> ownedState_;
  presonus::surface::SurfaceNetworkState &state_;
  std::unique_ptr<SubscriptionBridge> bridge_;
  std::unique_ptr<ListModel> ownedModel_; // only models allocated by this port
};
} // namespace Presonus::Surface
