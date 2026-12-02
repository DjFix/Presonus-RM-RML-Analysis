#include "core/public/coreformatter.h"
// Uncalled link anchor for the actual inline provider destructor/table.
// Optimized production objects may omit the otherwise unreferenced base table.
void formatterProviderTableAnchor(Core::Formatter *p) {
  p->Core::Formatter::~Formatter();
}
