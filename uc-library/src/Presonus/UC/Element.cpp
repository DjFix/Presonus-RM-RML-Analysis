#include "presonus/uc/element.hpp"

#include "presonus/uc/meta_element.hpp"

#include "presonus/uc/ElementFactory.hpp"
#include <limits>
#include <memory>
#include <new>
#include <stdexcept>

namespace Presonus::UC {
namespace {
constexpr char elementIdKey[] = "id";
} // namespace

Element::Element(const MetaElement &metadata) : metadata_(metadata) {}

Element::~Element() {
  for (auto *child : children_)
    delete child;
}

bool Element::isEmpty() const { return children_.isEmpty(); }

const MetaElement &Element::getMetaElement() const { return metadata_; }

int Element::getIndex(const Element *child) const {
  for (int index = 0; index < children_.count(); ++index)
    if (children_.at(index) == child)
      return index;
  return -1;
}

void Element::addChild(Element *child) {
  if (!child || child->parent_)
    throw std::invalid_argument("Element requires a detached child");
  for (auto *ancestor = this; ancestor; ancestor = ancestor->parent_)
    if (ancestor == child)
      throw std::invalid_argument("Element cannot adopt an ancestor");

  child->parent_ = this;
  try {
    if (!children_.add(child))
      throw std::bad_alloc();
  } catch (...) {
    child->parent_ = nullptr;
    throw;
  }
}

Element *Element::findChild(const char *name) const {
  for (auto *child : children_)
    if (child->name_ == name)
      return child;
  return nullptr;
}

Element *Element::getRoot() const {
  return parent_ ? parent_->getRoot() : nullptr;
}

bool Element::isElementClass(const char *className) const {
  return metadata_.isClass(className);
}

bool Element::load(const ElementAttributes &attributes) {
  name_ = attributes.lookupName(elementIdKey);
  return true;
}

bool Element::save(ElementAttributes &attributes) const {
  attributes.storeName(elementIdKey, name_.str());
  return true;
}

void Element::takeElements(Element &source) {
  for (const auto *ancestor = this; ancestor; ancestor = ancestor->parent_)
    if (ancestor == &source)
      throw std::invalid_argument(
          "Element cannot take children from itself or an ancestor");

  const int incoming = source.children_.count();
  if (incoming > std::numeric_limits<int>::max() - children_.count())
    throw std::bad_alloc();
  if (children_.count() + incoming > children_.getCapacity() &&
      !children_.resize(children_.count() + incoming))
    throw std::bad_alloc();

  for (auto *child : source.children_) {
    children_.add(child);
    child->parent_ = this;
  }
  source.children_.removeAll();
}

Element *Element::findClassElement(const char *name, bool create) {
  for (auto *child : children_)
    if (child->isElementClass(name))
      return child;
  if (!create)
    return nullptr;
  std::unique_ptr<Element> child(
      ElementFactory::instance().createElement(name));
  addChild(child.get());
  return child.release();
}
} // namespace Presonus::UC
