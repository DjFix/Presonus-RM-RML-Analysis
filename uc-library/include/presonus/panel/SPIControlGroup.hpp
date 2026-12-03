#pragma once
#include "core/public/corevector.h"
#include "presonus/panel/protocol_comm.hpp"
#include "presonus/surface_panel/ControlGroup.hpp"
#include <array>
#include <cstdint>
namespace presonus::spi_port {
// Independent transport boundary. LinuxTransfer submits an SPI_IOC_MESSAGE;
// ownership and opening of the descriptor remain with the caller.
struct Transfer {
  virtual ~Transfer() = default;
  virtual void submit(int descriptor, std::uint32_t request,
                      const std::uint8_t *transmit, std::uint8_t *receive,
                      int length) = 0;
};
class LinuxTransfer final : public Transfer {
public:
  void submit(int descriptor, std::uint32_t request,
              const std::uint8_t *transmit, std::uint8_t *receive,
              int length) override;
};
} // namespace presonus::spi_port
namespace Presonus::Panel {
// Portable source model using the actual ControlGroup implementation. Original
// ARM layout, complete virtual interfaces and binary interoperability
// unresolved.
class SPIControlGroup : public ControlGroup, public IPanelIO {
public:
  SPIControlGroup(int groupId, int groupArgument, int byteCount);
  ~SPIControlGroup() override;
  // Original ordinary return spellings remain unresolved; these match the
  // independent portable IPanelIO contract. RTTI establishes both public bases.
  int open(const char *path) override;
  int readMsg(Uart_Msg_Type &message) override;
  int writeMsg(Uart_Msg_Type &message) override;
  // Production constructor: transfers ownership on insertion; a full group
  // leaves ownership with the caller and still assigns this IO provider.
  // Both construction modes use this original owning add contract.
  void add(Control *control);
  int bitBang(long long value);
  // Independent borrowed-word/transport API; words stay caller-owned.
  // Explicit original add still owns successfully inserted controls.
  SPIControlGroup(const Core::ConstVector<std::uint32_t> &controls,
                  int byteCount, int descriptor,
                  presonus::spi_port::Transfer &transfer);
  // Source-port int return models observed r0=1; original return declaration
  // remains unresolved. Control is borrowed and never dereferenced.
  int broadcast(Control *control) override;
  // Direct source-port member hook. The native body leaves r0 unchanged;
  // the original return declaration and virtual interface remain unresolved.
  void sort();
  // Portable direct hook matching the observed absence of effects. Original
  // return and virtual declarations remain unresolved.
  void close() override;
  // The portable int represents the observed zero in r0. The original
  // return declaration remains unresolved.
  int enableHISpeed(bool enabled) override;
  void onIdle();
  void markDirty(bool value) { dirty = value; }
  bool isDirty() const { return dirty; }
  int transportDescriptor() const { return descriptor; }
  int payloadByteCount() const { return byteCount; }
  // Explicit source-port attachment; neither constructor performs device I/O.
  void attachTransport(int fd, presonus::spi_port::Transfer &provider) {
    descriptor = fd;
    transfer = &provider;
  }
  const std::array<std::uint8_t, 5> &transmitted() const { return transmit; }
  const std::array<std::uint8_t, 5> &received() const { return receive; }

private:
  // Null selects the inherited ControlGroup; a borrowed vector is never copied
  // into an unrelated second control collection.
  const Core::ConstVector<std::uint32_t> *borrowedWords = nullptr;
  int byteCount;
  int descriptor;
  presonus::spi_port::Transfer *transfer;
  bool dirty = false;
  std::array<std::uint8_t, 5> transmit{};
  std::array<std::uint8_t, 5> receive{};
};
} // namespace Presonus::Panel
