#pragma once
#include "core/portable/coreparams.h"
#include "presonus/uc/ServerComponent.hpp"
#include <cstdint>
#include <memory>
#include <string>
#include <vector>
struct SnapshotInput {
  std::string kind, path, text, formatter, interpolator;
  int msg = 0, clients = 0;
  bool publicParameter = false, root = false, suppressed = false,
       enabled = false;
  std::uint32_t value = 0, min = 0, max = 0, defaultValue = 0, mid = 0;
  std::vector<std::string> strings;
  std::vector<bool> nullStrings;
};
// Test-only raw virtual return snapshots live on REAL CCL parameter subobjects.
// This compares the app callback boundary domain; separate actual provider and
// typed factory/network/queue integration remain genuine linked source bodies.
std::unique_ptr<Core::Portable::Parameter>
makeSnapshot(const SnapshotInput &, Core::Portable::ParamInfo &);
std::unique_ptr<Presonus::UC::ServerComponent>
makeSnapshotComponent(Core::Portable::Parameter *);
