#include "core/portable/corefile.h"

// Genuine provider boundary, not a surrogate Core definition.
extern "C" void fileRequestCompletionProviderAnchor(
    Core::Portable::FileIOCompletionHandler *handler) {
  handler->onCancel();
}
