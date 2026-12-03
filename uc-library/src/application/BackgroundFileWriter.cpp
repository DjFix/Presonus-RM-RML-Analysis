#include "presonus/application/BackgroundFileWriter.hpp"
#include "core/portable/corefile.h"

BackgroundFileWriter::BackgroundFileWriter(Core::IO::MemoryStream *source,
                                           Core::Portable::FileName filename,
                                           bool decompress)
    : FileWriter(source), filename_(filename), decompress_(decompress) {}
BackgroundFileWriter::~BackgroundFileWriter() = default;
void BackgroundFileWriter::finish() {
  if (wasSuccessful()) {
    auto *data = new Core::IO::MemoryStream(8192);
    data->take(*static_cast<Core::IO::MemoryStream *>(getStream()));
    Core::Portable::FileIOManager::instance().addSaveTask(
        filename_, data, nullptr,
        decompress_ ? Core::Portable::FileStorageContext::kDecompress
                    : Core::Portable::FileStorageContext::kCopy);
  }
  Presonus::UC::FileRequestHandler::finish();
}
