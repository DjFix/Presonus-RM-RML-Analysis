#pragma once
#include "core/public/corevector.h"
namespace Presonus::UC {
class ParamElement;
class ParamRangeElement;
class StringListElement;
// Actual API output collections; portable Core storage, no ARM layout claim.
class ParamElementCollection : public Core::Vector<ParamElement *> {};
class ParamRangeCollection : public Core::Vector<ParamRangeElement *> {};
class StringListCollection : public Core::Vector<StringListElement *> {};
} // namespace Presonus::UC
