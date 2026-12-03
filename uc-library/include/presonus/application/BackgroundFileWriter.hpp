#pragma once
#include "core/portable/corefilename.h"
#include "core/public/corememstream.h"
#include "presonus/uc/file_services.hpp"

// Original global class scope and FileWriter base are established by RM13731
// RTTI/vtable evidence. Layout, source construction and ordinary return types
// remain portable adaptations; this is not an ARM ABI-compatible declaration.
class BackgroundFileWriter : public Presonus::UC::FileWriter {
public:
  // Independent setup API, not a recovered original constructor identity.
  // Takes exclusive ownership of a genuine MemoryStream (including subclasses).
  BackgroundFileWriter(Core::IO::MemoryStream *source,
                       Core::Portable::FileName filename, bool decompress);
  ~BackgroundFileWriter() override;
  void finish() override;

private:
  Core::Portable::FileName filename_;
  bool decompress_;
};
