#pragma once

#include "core/portable/corefile.h"

// Portable lifecycle subset. The application's load callback remains
// unresolved.
class FileRequestCompletionHandler
    : public Core::Portable::FileIOCompletionHandler {
public:
  ~FileRequestCompletionHandler() override;
  void onLoadFileCompleted(Core::IO::MemoryStream *data,
                           Core::CStringPtr filename) override = 0;
};
