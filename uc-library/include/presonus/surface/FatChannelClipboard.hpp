#pragma once
#include "core/portable/corestorage.h"
#include "core/public/corevector.h"

namespace Core::Portable {
class Component;
}
namespace Presonus {
class MixerClientComponentBase;
}
namespace Presonus::Surface {
// Source-port borrowed state; original ARM layout and declarations unresolved.
class FatChannelClipboard {
public:
  FatChannelClipboard();

  // Independent typed composition. Both borrowed objects must outlive this
  // clipboard. This adapter receives no original-method credit.
  void bindMixerRoot(Core::Portable::Component &root,
                     Presonus::MixerClientComponentBase &mixer) {
    mixerRoot_ = &root;
    mixer_ = &mixer;
  }
  void init(Core::Portable::Component *owner);
  void paste();

  // Portable void declarations. The original return types remain unresolved.
  void copy(Core::Portable::Component *source);
  void
  collectPasteChannels(Core::Vector<Core::Portable::Component *> &channels);

  // Independent source-port inspection and roster binding.
  bool portableHasOwner() const { return owner_ != nullptr; }
  bool portableHasSource() const { return source_ != nullptr; }
  Core::Portable::Component *portableSource() const { return source_; }
  Core::Vector<Core::Portable::Component *> &portableRoster() {
    return roster_;
  }

  class CopyPasteFilter : public Core::Portable::IStorageFilter {
  public:
    void *castTo(TypeID type) override {
      return type == Core::Portable::IStorageFilter::kTypeID
                 ? static_cast<Core::Portable::IStorageFilter *>(this)
                 : nullptr;
    }
    struct SourcePortConstruction {};
    explicit CopyPasteFilter(SourcePortConstruction) {}
    // Portable bool return, not an independently recovered original return.
    bool shouldSave(int type, const char *name, void *object) const override;
    bool shouldLoad(int type, const char *name, void *object) const override;
  };

private:
  Core::Portable::Component *mixerRoot_ = nullptr;
  Presonus::MixerClientComponentBase *mixer_ = nullptr;
  Core::Portable::Component *owner_ = nullptr;
  Core::Portable::Component *source_ = nullptr;
  Core::Vector<Core::Portable::Component *> roster_;
};
} // namespace Presonus::Surface
