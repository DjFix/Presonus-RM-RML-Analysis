#include "presonus/uc/ClientRootComponent.hpp"
#include "presonus/uc/client_implementation.hpp"
using namespace Presonus::UC;
void bindBorrowedCodecs(ClientRootComponent &root,
                        ClientImplementation &client) {
  static presonus::uc::ParamEditFactoryCodec edit;
  static presonus::uc::ParamValueFactoryCodec value;
  static presonus::uc::ParamStringFactoryCodec text;
  static presonus::uc::ParamColorFactoryCodec color;
  root.bindSourcePortParameterSender(client, edit, value, text, color);
}
