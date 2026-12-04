#pragma once
#include "presonus/DspComponent.hpp"
#include "presonus/dsp/ControllerInfo.hpp"
// Independent production adapter over actual CCL component/controller APIs.
struct FxDspSourceAdapter final : Presonus::dspcomponent_port::Boundary {
  Core::Portable::Component &component;
  Presonus::Dsp::Controller &controller;
  FxDspSourceAdapter(Core::Portable::Component &c, Presonus::Dsp::Controller &d)
      : component(c), controller(d) {}
  int count(Presonus::Dsp::IController &c) override {
    return c.getNumParameters();
  }
  float value(Presonus::Dsp::IController &c, int i) override {
    return c.getValue(i);
  }
  void set(Presonus::Dsp::IController &c, int i, float v) override {
    c.setValue(i, v);
  }
  unsigned flags(Presonus::Dsp::IController &) override {
    return controller.sourceState().word20;
  }
  void acknowledge(Presonus::Dsp::IController &c) override {
    c.flushParameterChanges();
  }
  bool readout(Presonus::Dsp::IController &c, int i) override {
    Presonus::Dsp::ParamInfo p{};
    c.getParameterInfo(p, i);
    return (p.flags & 1) != 0;
  }
  int load(const Core::Portable::InputStorage &s) override {
    return component.load(s);
  }
  void idle() override { component.onIdle(); }
  void changed(Core::Portable::Parameter *p, int i) override {
    component.paramChanged(p, i);
  }
};
