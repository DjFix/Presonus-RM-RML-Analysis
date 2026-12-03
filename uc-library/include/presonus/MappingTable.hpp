#pragma once
#include "core/portable/coreparams.h"
#include "core/public/corestringbuffer.h"
#include "core/public/corevector.h"
#include "core/public/gui/corecolor.h"
#include <cstring>
#include <memory>

namespace presonus::mapping {
class ItemOperations;
struct Entry;
class ExtendedOperations;
class ColorOperations;
} // namespace presonus::mapping

namespace Presonus {
namespace Surface {
class SurfaceRootComponent;
}
class IMainScreenPageController;
namespace Panel {
class Control;
}
// Intentional portable source contract. Members/constructor and return types
// below do not establish the firmware declaration, layout, or ARM32 ABI.
class MappingTable {
public:
  // Initialized source-port record. Borrowed provider lifetimes exceed the
  // item. A null alias is a valid native state. This models observed roles,
  // not original fields or ARM object layout.
  class Item {
  public:
    explicit Item(Core::Portable::AliasParam *alias = nullptr,
                  Panel::Control *control = nullptr)
        : alias(alias), control(control) {}
    Item(Core::Portable::AliasParam &alias, Panel::Control *control = nullptr)
        : Item(&alias, control) {}
    Item(const char *name, Core::Portable::AliasParam *alias);
    void setBlinkMode(const char *);
    void setInverseMode(bool);
    void setEnabled(bool);
    void setFullOff();
    void setImmediate(bool);
    static int translateMode(const char *);
    Core::Portable::AliasParam *alias;
    Panel::Control *control;
    // Source-port state; no original object layout or ownership assertion.
    Core::CStringBuffer<32> name;
    Core::CStringBuffer<32> defaultColor;
  };
  MappingTable();
  MappingTable(const presonus::mapping::Entry *sortedEntries, int count,
               presonus::mapping::ItemOperations &operations);
  // Copies of the owned source-port table share its stable roster and aliases.
  // Existing borrowed tables keep caller-owned records and alias lifetimes.
  struct OwnedItems {};
  MappingTable(OwnedItems, presonus::mapping::ItemOperations &operations);
  void addItem(const char *name);
  // Inspect sorted owned items. Keep the names of indexed items unchanged.
  // Borrowed tables and invalid indices return nullptr.
  const Item *sourcePortItemAt(int index) const;
  // Source-port return/static declaration; original layout and ABI unresolved.
  static bool extractPageName(const char *, Core::CStringBuffer<32> &,
                              Core::CStringBuffer<32> &);
  Item *findItem(const char *name) const;
  Core::Portable::Parameter *getHardwareParameter(const char *name) const;
  void setControlFullOff(const char *name);
  void setControlInverseMode(const char *name, bool state);
  void setControlEnabled(const char *name, bool state);
  void setControlImmediate(const char *name, bool state);

  void disconnectMixerParams();
  void disconnectTransportParams();
  // Independent binding for the observed concrete application delegate.
  void bindDelegate(Surface::SurfaceRootComponent *delegate) {
    delegate_ = delegate;
  }

  void connect(const char *, Core::Portable::Parameter *, const char *, bool);
  // Independent opt-in for concrete page objects; legacy borrowed gateways stay
  // in their existing domain. Set before installing pages for the new domain.
  void useTypedPageControllers() { typedPageControllers_ = true; }
  void setExtendedOperations(presonus::mapping::ExtendedOperations &);
  static void setColorOperations(presonus::mapping::ColorOperations &);
  void setControlBlinkMode(const char *, const char *);
  static int mapColor(const Core::Color &);
  static Core::Color mapColor(const char *);
  void addMainScreenPage(IMainScreenPageController *);
  // Independent source-port state observation, not an original ELF interface.
  int sourcePortPageCount() const { return pageCount_; }
  IMainScreenPageController *findPage(const char *) const;
  void setPanelControl(const char *, Panel::Control *, const char *);
  void connectAltParameter(const char *, Core::Portable::Parameter *);
  void connectTertiaryParameter(const char *, Core::Portable::Parameter *);
  void setControlColor(const char *, const char *);
  void setControlDefaultColor(const char *, const char *, bool);

private:
  // Independent shared helper for the two retained source-port traversals.
  static void disconnectItem(Item &);
  Surface::SurfaceRootComponent *delegate_ = nullptr;
  struct OwnedRoster;
  Core::ConstVector<presonus::mapping::Entry> ownedEntries() const;
  presonus::mapping::ExtendedOperations &extended() const;
  bool typedPageControllers_ = false;
  presonus::mapping::ExtendedOperations *extended_ = nullptr;
  IMainScreenPageController *pages_[128]{};
  int pageCount_ = 0;
  const presonus::mapping::Entry *entries_;
  int count_;
  presonus::mapping::ItemOperations &operations_;
  std::shared_ptr<OwnedRoster> ownedRoster_;
};
} // namespace Presonus

namespace presonus::mapping {
// Independent source-port record, not the original MappingTable::Item layout.
// Caller owns records, NUL-terminated names and opaque items for table
// lifetime. Input names must be nonnull, unique, lexically sorted and at most
// 31 bytes.
struct Entry {
  const char *name;
  Presonus::MappingTable::Item *item;
  bool operator==(const Entry &other) const {
    return std::strcmp(name, other.name) == 0;
  }
  bool operator>(const Entry &other) const {
    return std::strcmp(name, other.name) > 0;
  }
};
// Required application dependency boundary, deliberately no default/no-op
// provider. Original Item and panel behavior remain unresolved dependencies.
class ItemOperations {
public:
  virtual ~ItemOperations() = default;
  virtual void fullOff(Presonus::MappingTable::Item &) = 0;
  virtual void inverseMode(Presonus::MappingTable::Item &, bool) = 0;
  virtual void enabled(Presonus::MappingTable::Item &, bool) = 0;
  virtual void immediate(Presonus::MappingTable::Item &, bool) = 0;
};
} // namespace presonus::mapping

namespace presonus::mapping {
// Required independent application boundaries, not recovered object layouts.
// No default implementation; callers explicitly supply all dependencies.
class ColorOperations {
public:
  virtual ~ColorOperations() = default;
  virtual int map(Core::Color) = 0;
  virtual Core::Color map(const char *) = 0;
  virtual int enumFromString(const char *, int) = 0;
};
class ExtendedOperations {
public:
  virtual ~ExtendedOperations() = default;
  virtual void blink(Presonus::MappingTable::Item &, const char *) = 0;
  virtual const char *pageName(Presonus::IMainScreenPageController &) = 0;
  virtual Presonus::Panel::Control *control(Presonus::MappingTable::Item &) = 0;
  virtual void control(Presonus::MappingTable::Item &,
                       Presonus::Panel::Control *) = 0;
  virtual Core::Portable::Parameter *
  parameter(Presonus::MappingTable::Item &) = 0;
  virtual int translateMode(const char *) = 0;
  virtual void bind(Presonus::Panel::Control &, Core::Portable::Parameter *,
                    int) = 0;
  virtual Core::Portable::Parameter *alternate(Presonus::Panel::Control &,
                                               bool tertiary) = 0;
  virtual void alternate(Presonus::Panel::Control &,
                         Core::Portable::Parameter *, bool tertiary) = 0;
  virtual bool hasLED(Presonus::Panel::Control &) = 0;
  virtual void color(Presonus::Panel::Control &, int) = 0;
  virtual const char *defaultColor(Presonus::MappingTable::Item &) = 0;
  virtual void defaultColor(Presonus::MappingTable::Item &, const char *) = 0;
};
} // namespace presonus::mapping
