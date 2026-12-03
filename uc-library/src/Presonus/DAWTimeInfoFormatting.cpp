#include "presonus/DAWTimeInfo.hpp"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>
#include <stdexcept>
namespace {
// Exact four 20-byte rows at ELF VA 0x2430f0. Ordinary return declarations
// remain provisional. Formatting is a portable source port using real CCL.
struct Row {
  char separator[4];
  int width[4];
};
constexpr Row rows[] = {{{':', ':', '.', 0}, {2, 2, 2, 3}},
                        {{0, 0, 0, 0}, {9, 0, 0, 0}},
                        {{'.', '.', '.', 0}, {2, 2, 2, 2}},
                        {{':', ':', ':', ':'}, {2, 2, 2, 2}}};
double readDouble(const std::uint8_t *p) {
  std::uint64_t bits = 0;
  for (unsigned i = 0; i < 8; ++i)
    bits |= std::uint64_t(p[i]) << (8 * i);
  double v;
  std::memcpy(&v, &bits, 8);
  return v;
}
int readInt(const std::uint8_t *p) {
  std::uint32_t bits = 0;
  for (unsigned i = 0; i < 4; ++i)
    bits |= std::uint32_t(p[i]) << (8 * i);
  std::int32_t v;
  std::memcpy(&v, &bits, 4);
  return v;
}
std::int64_t toInt64(double value) {
  if (!std::isfinite(value) || value < -0x1p63 || value >= 0x1p63)
    throw std::domain_error("time outside finite int64 source-port domain");
  return static_cast<std::int64_t>(value);
}
int low32(std::int64_t v) {
  std::uint32_t b = static_cast<std::uint32_t>(v);
  std::int32_t r;
  std::memcpy(&r, &b, 4);
  return r;
}
} // namespace
namespace Presonus {
void DAWTimeInfo::FormatTable::printTimeCode(Core::CStringBuffer<32> &out,
                                             int format, int *values, int count,
                                             bool negative) {
  out.empty();
  if (negative)
    out.append("-");
  if (count <= 0)
    return;
  // Native has unchecked table/array indexing. Out-of-range counts are outside
  // the source-port contract rather than host undefined behavior.
  if (format < 0 || format >= 4 || count > 4 || !values)
    throw std::out_of_range("time format/count");
  const auto &row = rows[format];
  for (int i = 0; i < count; ++i) {
    Core::CStringBuffer<32> spec;
    spec.appendFormat("%%0%dd", row.width[i]);
    out.appendFormat(spec.str(), values[i]);
    if (i + 1 < count) {
      char sep[2] = {row.separator[i], 0};
      out.append(sep);
    }
  }
}
void DAWTimeInfo::makeTimeCodeString(Core::CStringBuffer<32> &out,
                                     double seconds) const {
  if (!sourceState_)
    throw std::logic_error("formatting requires typed source-port state");
  const auto &state = *sourceState_;
  int values[4]{};
  bool negative;
  if (!state.musicalDisplay) {
    negative = seconds < 0;
    auto ticks = toInt64(std::abs(seconds) * 1000.0 + 0.5);
    auto hours = ticks / 3600000;
    ticks -= hours * 3600000;
    auto minutes = ticks / 60000;
    ticks -= minutes * 60000;
    auto secs = ticks / 1000;
    values[0] = low32(hours);
    values[1] = low32(minutes);
    values[2] = low32(secs);
    values[3] = low32(ticks - secs * 1000);
    FormatTable::printTimeCode(out, 0, values, state.milliSeconds ? 4 : 3,
                               negative);
    return;
  }
  if (!state.tempoMap || !state.signatureMap)
    throw std::logic_error("musical formatting requires real maps");
  const double ppq = state.tempoMap->secondsToPpq(seconds) + 1e-5;
  const auto *item = state.signatureMap->findItem(ppq);
  const double signedTicks = (ppq - readDouble(item)) * 120.0;
  negative = signedTicks < 0;
  const double absoluteTicks = std::abs(signedTicks);
  auto ticks = toInt64(std::floor(absoluteTicks));
  int denominator = readInt(item + 12), numerator = readInt(item + 8);
  if (denominator <= 0 || denominator > 480 || numerator <= 0)
    throw std::domain_error("invalid source-port signature");
  const int beatTicks = 480 / denominator;
  const auto barTicks = std::int64_t(numerator) * beatTicks;
  if (barTicks > std::numeric_limits<int>::max())
    throw std::domain_error(
        "signature multiplication outside native signed domain");
  const auto bar = ticks / barTicks, rest = ticks - bar * barTicks;
  const auto beat = rest / beatTicks, remaining = rest - beat * beatTicks;
  const auto tick = remaining / 30;
  const double fraction =
      (double(remaining - tick * 30) + (absoluteTicks - double(ticks))) / 30.0;
  values[0] = low32(std::int64_t(readInt(item + 16)) + 1 + bar);
  values[1] = low32(beat + 1);
  values[2] = low32(tick + 1);
  values[3] = std::min(99, static_cast<int>(fraction * 100.0 + 0.5));
  FormatTable::printTimeCode(out, 2, values, 4, negative);
}
} // namespace Presonus
