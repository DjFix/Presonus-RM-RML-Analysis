#!/usr/bin/env python3
"""Audit Basic/Activity source partitions and installed role archives."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import shlex
import subprocess
import sys


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'registry'))
from adapter import snapshot as registry_snapshot
sys.path.insert(0,str(Path(__file__).resolve().parent))
from local_symbol_evidence.adapter import verify as verify_upgrade_task_locals, effective_explicit_rtti


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


# Portable component vtables use pinned provider types without host RTTI.
# Native deleting destructors use unsized delete; retain explicit per-TU contracts.
# These expected sources are reviewed literals, never learned from compile_commands.
PORTABLE_COMPONENT_NO_RTTI_SOURCES = frozenset({
    'src/Presonus/Surface/FatChannelClipboard.cpp',
    'src/Presonus/Surface/FatChannelClipboardPaste.cpp',
    'src/FileRequestCompletionHandler.cpp',
    'src/ColorButton.cpp',
    'src/DefaultMeterInterpolator.cpp',
    'src/IconManager.cpp',
    'src/LPFControl.cpp',
    'src/ParamHelper.cpp',
    'src/Presonus/DAWClientComponent.cpp',
    'src/Presonus/DAWDeviceFolder.cpp',
    'src/Presonus/DAWDeviceSlot.cpp',
    'src/Presonus/DAWFocusChannel.cpp',
    'src/Presonus/DisplayManagerInstance.cpp',
    'src/Presonus/Dsp/EQ5Controller.cpp',
    'src/Presonus/GRMeterMaid.cpp',
    'src/Presonus/IDAWDialogHandler.cpp',
    'src/Presonus/LcdView.cpp',
    'src/Presonus/MackieControlModel.cpp',
    'src/Presonus/MainLCDComponent.cpp',
    'src/Presonus/Mixer/AutoFilterGroupManager.cpp',
    'src/Presonus/Mixer/ChannelDCAComponent.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT1.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT2.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT3.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT4.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT5.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT6.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT7.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT8.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT9.cpp',
    'src/Presonus/Mixer/FXComponent.cpp',
    'src/Presonus/Mixer/FxReverbNumFormatter.cpp',
    'src/Presonus/Mixer/PreDelayFormatterT6.cpp',
    'src/Presonus/Mixer/PreDelayFormatterT7.cpp',
    'src/Presonus/Mixer/PreDelayFormatterT8.cpp',
    'src/Presonus/Mixer/PreDelayFormatterT9.cpp',
    'src/Presonus/Network/WIFIManager.cpp',
    'src/Presonus/Network/WIFITasks.cpp',
    'src/Presonus/PageComponent.cpp',
    'src/Presonus/Panel/FXPresetRecallComponent.cpp',
    'src/Presonus/Panel/Fat24FrontPanelComponent.cpp',
    'src/Presonus/Panel/MeterPeakControl.cpp',
    'src/Presonus/Panel/RogueFrontPanelComponent.cpp',
    'src/Presonus/Panel/StormFrontPanelComponent.cpp',
    'src/Presonus/SpectrumPainter.cpp',
    'src/Presonus/Surface/CalibrateTouchComponent.cpp',
    'src/Presonus/Surface/ChannelPresetsPageComponent.cpp',
    'src/Presonus/Surface/FatChannelClipboardSelection.cpp',
    'src/Presonus/Surface/GeqPresetsPageComponent.cpp',
    'src/Presonus/Surface/LockoutPageComponent.cpp',
    'src/Presonus/Surface/MainScreenComponent.cpp',
    'src/Presonus/Surface/PreampsPageComponent.cpp',
    'src/Presonus/Surface/PresetsPageComponent.cpp',
    'src/Presonus/Surface/ScenesPageComponent.cpp',
    'src/Presonus/Surface/SoloPageComponent.cpp',
    'src/Presonus/Surface/StChannelSettingsPageComponent.cpp',
    'src/Presonus/TargetedComponent.cpp',
    'src/Presonus/ThroughputTest.cpp',
    'src/Presonus/UC/Format/Celsius.cpp',
    'src/Presonus/UC/Format/ChannelNameFormatter.cpp',
    'src/Presonus/UC/ServerRootComponent.cpp',
    'src/application/SurfaceApplicationClientRelease.cpp',
    'src/application/SurfaceApplicationSkinDirectory.cpp',
    'src/surface_panel/DigitalPotControl.cpp',
})
NO_SIZED_DEALLOCATION_SOURCES = frozenset({
    'src/Presonus/UC/Element.cpp',
    'src/Presonus/UC/MetaElement.cpp',
    'src/Presonus/UC/ElementFactory.cpp',
    'src/Presonus/UC/RootElement.cpp',
    'src/Presonus/UC/ParamElement.cpp',
    'src/Presonus/UC/ParamListElement.cpp',
    'src/Presonus/UC/ForEachStatement.cpp',
    'src/Presonus/UC/ForEachParamStatement.cpp',
    'src/Presonus/UC/IncludeElement.cpp',
    'src/Presonus/UC/FallbackElement.cpp',
    'src/Presonus/UC/TemplateElement.cpp',
    'src/Presonus/UC/ComponentElement.cpp',
    'src/Presonus/UC/ParamRange.cpp',
    'src/FileRequestCompletionHandler.cpp',
    'src/DefaultMeterInterpolator.cpp',
    'src/LPFControl.cpp',
    'src/Presonus/DAWDeviceFolder.cpp',
    'src/Presonus/DAWDeviceSlot.cpp',
    'src/Presonus/DisplayManagerInstance.cpp',
    'src/Presonus/Dsp/CompController.cpp',
    'src/Presonus/Dsp/EQ5Controller.cpp',
    'src/Presonus/Dsp/GateController.cpp',
    'src/Presonus/Dsp/LimiterController.cpp',
    'src/Presonus/DspComponent.cpp',
    'src/Presonus/GRMeterMaid.cpp',
    'src/Presonus/IFaderUnit.cpp',
    'src/Presonus/LinkableComponent.cpp',
    'src/Presonus/MainLCDComponent.cpp',
    'src/Presonus/MeterBallistics.cpp',
    'src/Presonus/MeterMaid.cpp',
    'src/Presonus/Mixer/AutoFilterGroupManager.cpp',
    'src/Presonus/Mixer/BeastMixerComponent.cpp',
    'src/Presonus/Mixer/ChannelDCAComponent.cpp',
    'src/Presonus/Mixer/DCALevelHandler.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT1.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT2.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT3.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT4.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT5.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT6.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT7.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT8.cpp',
    'src/Presonus/Mixer/DecayTimeFormatterT9.cpp',
    'src/Presonus/Mixer/EQComponent.cpp',
    'src/Presonus/Mixer/EarlyRefFormatterT2.cpp',
    'src/Presonus/Mixer/EarlyRefFormatterT3.cpp',
    'src/Presonus/Mixer/FxReverbNumFormatter.cpp',
    'src/Presonus/Mixer/GEQComponent.cpp',
    'src/Presonus/Mixer/GateComponent.cpp',
    'src/Presonus/Mixer/HPFilterComponent.cpp',
    'src/Presonus/Mixer/LPFilterComponent.cpp',
    'src/Presonus/Mixer/LimiterComponent.cpp',
    'src/Presonus/Mixer/MonoMainComponent.cpp',
    'src/Presonus/Mixer/PreDelayFormatterT2.cpp',
    'src/Presonus/Mixer/PreDelayFormatterT3.cpp',
    'src/Presonus/Mixer/PreDelayFormatterT4.cpp',
    'src/Presonus/Mixer/PreDelayFormatterT6.cpp',
    'src/Presonus/Mixer/PreDelayFormatterT7.cpp',
    'src/Presonus/Mixer/PreDelayFormatterT8.cpp',
    'src/Presonus/Mixer/PreDelayFormatterT9.cpp',
    'src/Presonus/Mixer/StormMixerComponent.cpp',
    'src/Presonus/Mixer/TapeInputComponent.cpp',
    'src/Presonus/Panel/Book.cpp',
    'src/Presonus/Panel/Element.cpp',
    'src/Presonus/Panel/FieldElement.cpp',
    'src/Presonus/Panel/FillElement.cpp',
    'src/Presonus/Panel/GambitPanelComponent.cpp',
    'src/Presonus/Panel/MeterPeakControl.cpp',
    'src/Presonus/Panel/OffscreenElement.cpp',
    'src/Presonus/Panel/Page.cpp',
    'src/Presonus/Panel/StaticElement.cpp',
    'src/Presonus/Panel/StormFrontPanelComponent.cpp',
    'src/Presonus/Panel/TextEntryElement.cpp',
    'src/Presonus/Panel/WolverinePanelComponent.cpp',
    'src/Presonus/Surface/AssignEditPageComponent.cpp',
    'src/Presonus/Surface/CalibrateTouchComponent.cpp',
    'src/Presonus/Surface/ChannelInfoPageComponent.cpp',
    'src/Presonus/Surface/DAWMixerHandler.cpp',
    'src/Presonus/Surface/FirmwarePageComponent.cpp',
    'src/Presonus/Surface/GroupsEditPageComponent.cpp',
    'src/Presonus/Surface/MainScreenComponent.cpp',
    'src/Presonus/Surface/MappingComponent.cpp',
    'src/Presonus/Surface/SLMixerEncoder.cpp',
    'src/Presonus/Surface/ScenesPageComponent.cpp',
    'src/Presonus/Surface/SoloPageComponent.cpp',
    'src/Presonus/ThroughputTest.cpp',
    'src/Presonus/UC/DataElement.cpp',
    'src/Presonus/UC/ElementValueParsing.cpp',
    'src/Presonus/UC/Format/ChannelNameFormatter.cpp',
    'src/Presonus/UC/ParamRangeElement.cpp',
    'src/Presonus/UC/StringElement.cpp',
    'src/Presonus/UC/StringListElement.cpp',
    'src/surface_panel/ControlHelpers.cpp',
    'src/surface_panel/DigitalPotControl.cpp',
    'src/Presonus/SLChannelLifecycle.cpp',
    'src/Presonus/SLChannelInitialization.cpp',
    'src/Presonus/SLChannelLinking.cpp',
    'src/Presonus/SLChannelMetering.cpp',
    'src/Presonus/SLStereoChannel.cpp',
    'src/Presonus/SLCascadeMeteringChannel.cpp',
    'src/Presonus/SLRackFXBusComponent.cpp',
    'src/Presonus/SLRackFXReturnComponent.cpp',
    'src/Presonus/SLRackMonoBusComponent.cpp',
    'src/Presonus/SLRackMonoMainComponent.cpp',
    'src/Presonus/SLRackStereoLineComponent.cpp',
    'src/Presonus/SLRackStereoMainComponent.cpp',
    'src/Presonus/SLRackTalkbackComponent.cpp',
    'src/Presonus/MixerClientSelection.cpp',
    'src/Presonus/MeterBallisticsIdle.cpp',
    'src/Presonus/UC/ClientParameterChanges.cpp',
    'src/Presonus/UC/ClientRootParameterChanges.cpp',
})



# Finite Next47 source-provider contracts; accepted lifecycle/Panel versus UC callback modes.
NEXT47_NO_RTTI_SOURCES = frozenset({'src/Presonus/StormMuteGroupLifecycle.cpp', 'src/Presonus/Panel/PanelRegistrarVersion.cpp', 'src/Presonus/DAWClientLifecycle.cpp', 'src/Presonus/Panel/RackPanelUartTest.cpp', 'src/Presonus/StormMixSceneLifecycle.cpp', 'src/Presonus/Panel/RackPanelDiagnosticLights.cpp', 'src/Presonus/StormMuteGroupInitialization.cpp'})
NEXT47_RTTI_CXX20_SOURCES = frozenset({'src/Presonus/UC/ServerComponentParameterChanges.cpp', 'src/Presonus/UC/ServerRootParameterSender.cpp', 'src/Presonus/UC/ServerImplementationSendToClients.cpp'})

NEXT47_RTTI_CXX17_SOURCES = frozenset({'src/Presonus/MeterOwnedLifecycle.cpp'})

NEXT24_NO_RTTI_SOURCES = frozenset({
    'src/Presonus/Panel/ControlRegistrarLifecycle.cpp',
    'src/Presonus/Panel/RegistrarGroupConstruction.cpp',
    'src/Presonus/Panel/PanelRegistrarLifecycle.cpp',
})


def check_production_compile_contracts(lib, build, groups):
    """Shared strict compile/role contracts, available before expensive CTest."""
    all_sources=set().union(*groups.values())
    counts=Counter();actual_groups={key:set() for key in groups};flags_by_source={}
    for item in json.loads((build/'compile_commands.json').read_text()):
        flags=item.get('command',' '.join(item.get('arguments',[])))
        match=re.search(r'CMakeFiles/presonus_(common|cs18|rm)_objects\.dir',flags)
        if not match:continue
        source=str(Path(item['file']).resolve().relative_to(lib))
        counts[source]+=1;actual_groups[match[1]].add(source);flags_by_source[source]=flags
        if source in NEXT24_NO_RTTI_SOURCES:
            assert effective_explicit_rtti(flags) is False, ('Next24 ordered no-RTTI contract', source)
        if source in NEXT47_NO_RTTI_SOURCES | NEXT47_RTTI_CXX20_SOURCES | NEXT47_RTTI_CXX17_SOURCES:
            tokens = shlex.split(flags)
            assert effective_explicit_rtti(flags) is (source in NEXT47_RTTI_CXX20_SOURCES | NEXT47_RTTI_CXX17_SOURCES), ('Next47 ordered RTTI contract', source)
            lto = [x for x in tokens if x == '-fno-lto' or x == '-flto' or x.startswith('-flto=')]
            assert lto[-1:] == ['-fno-lto'], ('Next47 ordered no-LTO contract', source)
            standard = [x for x in tokens if x.startswith('-std=')]
            if source in NEXT47_RTTI_CXX20_SOURCES:
                assert standard[-1:] == ['-std=c++20'], ('Next47 callback C++20 contract', source)
            else:
                assert not standard or standard[-1] in {'-std=c++17', '-std=gnu++17'}, ('Next47 lifecycle/Panel C++17 contract', source)
        if source in {'src/Presonus/UC/ServerComponent.cpp','src/Presonus/Mixer/MixerComponentBase.cpp','src/Presonus/AVB/AvbComponentRouting.cpp'}:
            assert effective_explicit_rtti(flags) is True, ('Required owning-TU RTTI contract',source)
        assert ('-fno-rtti' in flags and source not in {'src/Presonus/UC/ServerComponent.cpp', 'src/Presonus/Mixer/MixerComponentBase.cpp', 'src/Presonus/AVB/AvbComponentRouting.cpp'}) == (source in {'src/Presonus/Dsp/LimiterController.cpp','src/Presonus/DynamicsControl.cpp','src/Presonus/Mixer/DCALevelHandler.cpp','src/Presonus/Panel/GambitPanelComponent.cpp','src/Presonus/Panel/WolverinePanelComponent.cpp','src/Presonus/Panel/AlertBook.cpp','src/Presonus/Surface/MixSettingsPageComponent.cpp','src/Presonus/Surface/ChannelInfoPageComponent.cpp','src/Presonus/Mixer/TalkbackInputComponent.cpp','src/Presonus/Surface/TransportHandler.cpp','src/Presonus/Surface/FXEditPageComponent.cpp','src/Presonus/Surface/FXHomePageComponent.cpp','src/Presonus/Surface/FxPresetsPageComponent.cpp','src/Presonus/Surface/TBRoutingPageComponent.cpp','src/Presonus/Mixer/PermissionsComponent.cpp','src/Presonus/SLChannel.cpp','src/Presonus/Mixer/ScaledTimeFormatter.cpp','src/Presonus/Mixer/FilterQFormatter.cpp','src/Presonus/Mixer/GeqGainFormatter.cpp','src/Presonus/Mixer/DecayTimeFormatter.cpp','src/Presonus/Mixer/FeedbackFormatter.cpp','src/Presonus/NOAA/TCardRouterInitialization.cpp','src/Presonus/NOAA/TCardRouterScript.cpp','src/Presonus/DICE/Dice3ManagerServices.cpp','src/portable/dice/CclManagerServices.cpp','src/mixer_dsp/Interpolators.cpp','src/mixer_dsp/Dsp.cpp','src/mixer_dsp/Formatters.cpp','src/mixer_dsp/AdditionalFormatters.cpp','src/Presonus/DICE/Dice3ManagerLifecycle.cpp','src/portable/dice/CclManagerOwnedRuntime.cpp','src/portable/dice/ManagerWorkerGuard.cpp','src/Presonus/Dsp/FaderCurveInterpolator.cpp','src/Presonus/Dsp/GateMeterInterpolators.cpp','src/Presonus/UC/MessageAttributes.cpp','src/Presonus/Dsp/ParamDescriptorList.cpp','src/Presonus/Dsp/EqSourceProviders.cpp','src/Presonus/UC/MessageAttributesEvent.cpp','src/Presonus/UC/MutableMessageEvent.cpp','src/Presonus/UC/MessageQueue.cpp','src/Presonus/Dsp/FaderInterpolator.cpp','src/Presonus/NOAA/TCardHandlerProperties.cpp','src/Presonus/NOAA/TCardUCNetHandlerIO.cpp','src/Presonus/Dsp/CompressorSourceProviders.cpp','src/Presonus/Dsp/GateSourceProviders.cpp','src/Presonus/Dsp/GEQSourceProviders.cpp','src/Presonus/NOAA/TCardRouterBusRoutes.cpp','src/Presonus/NOAA/TCardRouterGeqInputRoutes.cpp','src/Presonus/NOAA/TCardRouterMixerInputRoutes.cpp','src/Presonus/Dsp/MillisecondsFormatterSingleton.cpp','src/Presonus/UC/Format/OnOff.cpp','src/Presonus/StormMixSceneComponent.cpp','src/Presonus/PanControl.cpp','src/Presonus/LinkControl.cpp','src/Presonus/Surface/WifiSetupComponent.cpp','src/Presonus/Surface/CapturePageComponent.cpp','src/Presonus/Panel/GeqUIComponent.cpp','src/Presonus/Panel/PresetComponent.cpp','src/Presonus/Mixer/NetworkSelectComponent.cpp','src/Presonus/Surface/NetworkSetupComponent.cpp','src/Presonus/Surface/RadioToggleButton.cpp','src/Presonus/Panel/RackPanelComponent.cpp','src/Presonus/MeterControl.cpp','src/Presonus/StormMuteGroupComponent.cpp','src/Presonus/Surface/MappingComponent.cpp','src/Presonus/Surface/NetworkListSelection.cpp','src/Presonus/MeterControl.cpp','src/Presonus/MackieControlUnit.cpp','src/Presonus/MixerSceneLoader.cpp','src/Presonus/Panel/SPIControl.cpp','src/Presonus/Panel/FxPresetComponent.cpp','src/Presonus/Panel/PresetComponentSlotPaths.cpp','src/Presonus/PotControl.cpp','src/Presonus/FocusHelperButton.cpp','src/Presonus/AllMutesGroup.cpp','src/Presonus/FileMuteGroup.cpp','src/Presonus/McuVpotControl.cpp','src/Presonus/MackieControlModelHostConnection.cpp','src/Presonus/Surface/MidiMixerControls.cpp','src/Presonus/FaderUnitComponent.cpp','src/Presonus/MackieControlExtender.cpp','src/Presonus/MackieControlComponent.cpp','src/Presonus/Surface/AudioUtilitiesPage.cpp','src/Presonus/Surface/StartPageComponent.cpp','src/Presonus/Surface/FaderUtilitiesPage.cpp','src/Presonus/AVB/AvbComponentChannels.cpp','src/Presonus/AVB/SurfaceAvbComponent.cpp','src/Presonus/Mixer/NetworkSetupMixerBinding.cpp','src/Presonus/Surface/NetworkSetupSlaveLookup.cpp','src/Presonus/AssignmentHandlerRegistration.cpp','src/Presonus/Surface/DAWMixerActivation.cpp','src/Presonus/Surface/SLMixerGeqState.cpp','src/Presonus/Surface/GeqPageComponent.cpp','src/Presonus/Surface/EQPageObservers.cpp','src/Presonus/Surface/PresetsPageMappingController.cpp','src/Presonus/Surface/MappingMainMixLock.cpp','src/Presonus/Surface/SurfaceChannelComponent.cpp','src/Presonus/Surface/ScribbleStripController.cpp','src/Presonus/Surface/SurfaceOutputComponent.cpp','src/Presonus/Surface/SurfaceInputComponent.cpp','src/Presonus/Surface/MarkerPageComponent.cpp','src/Presonus/Surface/DAWDialogHandler.cpp','src/Presonus/Surface/DawFxPageMapping.cpp','src/Presonus/Surface/MidiMixerState.cpp','src/Presonus/Panel/PanelComponentLifecycle.cpp','src/Presonus/Panel/FrontPanelLifecycle.cpp','src/Presonus/Mixer/AVBRemoteMixerHandler.cpp','src/Presonus/Mixer/AVBCascadeConnections.cpp','src/Presonus/Panel/ChannelPresetComponent.cpp','src/Presonus/Panel/GeqPresetComponent.cpp','src/Presonus/Panel/ScenesComponent.cpp','src/Presonus/PanControlBindings.cpp','src/Presonus/MeterControlConnection.cpp','src/Presonus/MeterScaleControl.cpp','src/Presonus/Surface/MuteGroupsComponent.cpp','src/Presonus/VUMeterControl.cpp'} | PORTABLE_COMPONENT_NO_RTTI_SOURCES | NEXT47_NO_RTTI_SOURCES | NEXT24_NO_RTTI_SOURCES), source
        if source in {'src/Presonus/Panel/AlertBook.cpp','src/Presonus/Surface/MixSettingsPageComponent.cpp','src/Presonus/Surface/ChannelInfoPageComponent.cpp'}:
            assert all(option in flags for option in ('-fno-lto','-fno-rtti','-fno-fast-math','-ffp-contract=off')), source
        assert ('-fno-sized-deallocation' in flags) == (source in NO_SIZED_DEALLOCATION_SOURCES), source
        if source=='src/Presonus/Dsp/EQ4Controller.cpp':
            assert all(option in flags for option in ('-std=c++20', '-fno-fast-math', '-ffp-contract=off')), source
        if source=='src/Presonus/Dsp/EQ5Controller.cpp':
            assert all(option in flags for option in ('-std=c++20', '-fno-rtti', '-ffp-contract=off', '-fno-sized-deallocation')), source
        if source in {'src/Presonus/LcdView.cpp', 'src/Presonus/Dsp/GateController.cpp', 'src/Presonus/Dsp/CompController.cpp'}:
            assert '-std=c++20' in flags, source
        if source=='src/Presonus/Dsp/GateController.cpp':
            assert all(option in flags for option in ('-fno-fast-math', '-ffp-contract=off')), source
        if source=='src/Presonus/UC/ServerRootComponent.cpp':
            assert all(option in flags for option in ('-std=c++20', '-fno-lto', '-fno-fast-math', '-ffp-contract=off')), source
        if source=='src/application/SurfaceApplicationSkinDirectory.cpp':
            assert '-fno-lto' in flags, source
        if source=='src/Presonus/DAWClientComponent.cpp':
            assert all(option in flags for option in ('-fno-lto', '-ffunction-sections', '-fdata-sections')), source
        if source=='src/Presonus/MeterControl.cpp':
            assert all(option in flags for option in ('-std=c++20', '-DNDEBUG=1', '-fno-lto', '-fno-fast-math', '-ffp-contract=off')), source
        if source=='src/Presonus/DAWFocusChannel.cpp':
            assert all(option in flags for option in ('-std=c++20', '-fno-rtti')), source
        if source in {'src/Presonus/DAWDeviceFolder.cpp', 'src/Presonus/DAWDeviceSlot.cpp'}:
            assert '-std=c++20' in flags, source
        if source == 'src/Presonus/Dsp/LimiterController.cpp':
            assert all(option in flags for option in ('-std=c++20', '-fno-fast-math', '-ffp-contract=off')), source
        if source == 'src/Presonus/Mixer/DCALevelHandler.cpp':
            assert '-fno-lto' in flags, source
        if source == 'src/Presonus/Mixer/InputComponent.cpp':
            assert re.findall(r'(?:^|\s)-ffp-contract=(\S+)', flags)[-1:] == ['off'], source
        if source == 'src/Presonus/Mixer/StormMixerComponent.cpp':
            assert re.findall(r'(?:^|\s)(-O\S+)', flags)[-1] == '-O0', source
        assert '-Ulinux' in flags and '-pthread' in flags
        assert '-DPRESONUS_HAS_UPSTREAM_CORE=1' in flags and '-DCORE_USE_OPENSSL=1' in flags
        if source.endswith(('Presonus/UC/Format/OnOff.cpp','Presonus/Dsp/CompressorParameterList.cpp','Presonus/Dsp/GateParameterList.cpp','Presonus/Dsp/GateSourceProviders.cpp','Presonus/Dsp/GEQParameterList.cpp','Presonus/Dsp/GEQSourceProviders.cpp','Presonus/Dsp/MillisecondsFormatterSingleton.cpp','Presonus/Dsp/CompressorSourceProviders.cpp','Presonus/Dsp/EqParameterLists.cpp','Presonus/Dsp/Eq8LimiterParameterLists.cpp','Presonus/Dsp/FilterParameterLists.cpp','Presonus/Dsp/FaderInterpolator.cpp','Presonus/Dsp/EqSourceProviders.cpp','Presonus/Dsp/ParamDescriptorList.cpp','Presonus/Dsp/GateMeterInterpolators.cpp','mixer_dsp/Dsp.cpp','mixer_dsp/FilterControllers.cpp','surface_panel/DbTable.cpp','surface_panel/MeterControl.cpp')):
            assert '-fno-fast-math' in flags and '-ffp-contract=off' in flags
            if 'clang' in flags.split()[0]:assert '-ffp-model=strict' in flags
        if source.endswith(('surface_panel/DbTable.cpp','surface_panel/MeterControl.cpp')):assert '-fno-builtin-powf' in flags
        if source.endswith('DICE/Dice3Programmer.cpp'):assert '-fno-fast-math' in flags
    assert {'src/mixer_dsp/Interpolators.cpp','src/mixer_dsp/Logarithm.cpp','src/mixer_dsp/Formatters.cpp','src/mixer_dsp/Power.cpp','src/Presonus/UC/UDPDiscoveryServices.cpp'} <= groups['common']
    for name in ('src/Presonus/Mixer/ScaledTimeFormatter.cpp','src/Presonus/Mixer/FilterQFormatter.cpp','src/Presonus/Mixer/GeqGainFormatter.cpp','src/mixer_dsp/Dsp.cpp','src/Presonus/Mixer/DecayTimeFormatter.cpp','src/Presonus/Mixer/FeedbackFormatter.cpp','src/mixer_dsp/Interpolators.cpp','src/mixer_dsp/Logarithm.cpp','src/mixer_dsp/Formatters.cpp','src/mixer_dsp/Power.cpp','src/mixer_dsp/AdditionalFormatters.cpp'):
        for option in ('-fno-lto','-fno-fast-math','-ffp-contract=off','-frounding-math','-fno-builtin'):
            assert option in flags_by_source[name], (name,option)
    assert 'src/mixer_dsp/AdditionalFormatters.cpp' in groups['common'] and 'src/utilities/StringUtils.cpp' in groups['cs18']
    assert {'src/Presonus/UC/UDPDiscoveryLifecycle.cpp','src/portable/dice/OwnedUartServices.cpp'} <= groups['common']
    assert {'src/Presonus/DICE/Dice3ManagerLifecycle.cpp','src/portable/dice/CclManagerOwnedRuntime.cpp','src/portable/dice/ManagerWorkerGuard.cpp'} <= groups['cs18']
    assert 'src/Presonus/Dsp/FaderCurveInterpolator.cpp' in groups['common']
    assert {'src/Presonus/UC/DicePacketQueueLifetime.cpp','src/Presonus/NOAA/TCardRouterCommands.cpp','src/portable/noaa/RouterLookupImage.cpp'} <= groups['rm']
    for option in ('-fno-lto','-fno-fast-math','-ffp-contract=off','-frounding-math','-fno-builtin'):
        assert option in flags_by_source['src/Presonus/Dsp/FaderCurveInterpolator.cpp']
    for source, flags in flags_by_source.items():
        private_include = bool(re.search(r'(?:^|\s)-I\s*'+re.escape(str(lib/'src/mixer_dsp'))+r'(?:\s|$)',flags))
        assert private_include == (source in {'src/Presonus/Dsp/FaderCurveInterpolator.cpp','src/Presonus/Dsp/EqSourceProviders.cpp'}), source
    assert set(counts)==all_sources and set(counts.values())=={1}
    assert actual_groups==groups
    return counts


def audit_relocated_codecs(lib, build, prefix, dependencies, work, run):
    """Force codec objects into each consumer and bind their actual headers."""
    codec_project = lib / 'tests/installed_codecs'
    png_sample = lib.parent / 'third_party/libpng-reference-1.6.10/pngtest.png'
    cmake = lib / '.venv/bin/cmake'
    sdk = build / 'upstream-core/sdk'
    includes = prefix / 'include/presonus-core-codecs'
    archives = ('libpresonus_png.a', 'libpresonus_zlib.a')
    headers = ('png.h', 'pngconf.h', 'pnglibconf.h', 'zlib.h', 'zconf.h')
    providers = {}
    for name in (*('lib/' + archive for archive in archives),
                 *('include/presonus-core-codecs/' + header for header in headers)):
        providers[name] = sha(prefix / name)
        assert providers[name] == sha(sdk / name), name

    codec_build = work / 'codec-build'
    run('codec-configure', [
        cmake, '-G', 'Unix Makefiles', '-S', codec_project, '-B', codec_build,
        '-DCMAKE_BUILD_TYPE=Release', '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON',
        '-Dpresonus_uc_DIR=' + str(prefix / 'lib/cmake/presonus_uc'),
        '-DPresonusCore_DIR=' + str(prefix / 'lib/cmake/PresonusCore'),
        '-DCMAKE_PREFIX_PATH=' + str(prefix) + ';' + str(dependencies),
        '-DCoreDNSSD_LIBRARY=' + str(dependencies / 'lib/x86_64-linux-gnu/libdns_sd.so'),
        '-DPNG_SAMPLE=' + str(png_sample),
    ])
    system_codec = r'(?<![\w-])lib(?:png[^/\s]*|z)\.(?:a|so(?:[.\d]+)?)(?![\w-])'
    roles = {}
    for role in ('core', 'cs18', 'rm'):
        target = 'codec_' + role
        link_trace = run(target + '-link', [cmake, '--build', codec_build, '--target', target])
        for archive in archives:
            assert str(prefix / 'lib' / archive) in link_trace.splitlines(), (target, archive)
        assert not re.search(system_codec, link_trace), target
        executable = codec_build / target
        for tool in ('ldd', 'readelf'):
            argv = ['/usr/bin/' + tool, executable] if tool == 'ldd' else [
                '/usr/bin/readelf', '-d', executable]
            assert not re.search(system_codec, run(target + '-' + tool, argv)), target
        symbols = run(target + '-nm', ['nm', '-g', '--defined-only', executable])
        defined = {line.split()[-1] for line in symbols.splitlines() if line.split()}
        assert {'png_image_finish_read', 'png_access_version_number',
                'zlibVersion', 'compress', 'uncompress'} <= defined, target

        depfile = codec_build / 'CMakeFiles' / (target + '.dir') / 'CodecSmoke.cpp.o.d'
        paths = [Path(entry) for entry in depfile.read_text().replace('\\\n', ' ').split()
                 if Path(entry).name in headers]
        assert set(paths) == {includes / header for header in headers}, (target, paths)
        roles[role] = {'executable_sha256': sha(executable), 'depfile_sha256': sha(depfile)}
    run('codec-tests', [
        lib / '.venv/bin/ctest', '--test-dir', codec_build, '--output-on-failure', '-V'])
    return {'passed': True, 'roles': roles, 'provider_sha256': providers,
            'sample_sha256': sha(png_sample),
            'probe_source_sha256': sha(codec_project / 'CodecSmoke.cpp'),
            'probe_cmake_sha256': sha(codec_project / 'CMakeLists.txt')}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repository',type=Path)
    parser.add_argument('--build',type=Path,required=True)
    parser.add_argument('--prefix',type=Path,required=True)
    parser.add_argument('--registry-db',type=Path,help='Explicit SQLite registry; defaults to ACTIVE')
    parser.add_argument('--local-symbol-receipts',type=Path)
    args=parser.parse_args()
    repo=args.repository.resolve();lib=repo/'uc-library'
    build=(repo/args.build).resolve();prefix=(repo/args.prefix).resolve()
    assert build.is_relative_to(repo/'temp') and prefix.is_relative_to(repo/'temp')
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    work=repo/'temp/role-build-audit'/stamp;work.mkdir(parents=True)
    (work/'tmp').mkdir()
    env=dict(os.environ,TMPDIR=str(work/'tmp'),TMP=str(work/'tmp'),TEMP=str(work/'tmp'))
    commands=[]
    def run(name,argv):
        result=subprocess.run(list(map(str,argv)),cwd=repo,env=env,text=True,
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        (work/(name+'.log')).write_text('COMMAND '+repr(list(map(str,argv)))+'\n'+result.stdout)
        commands.append(dict(name=name,argv=list(map(str,argv)),returncode=result.returncode))
        (work/'commands.json').write_text(json.dumps(commands,indent=2)+'\n')
        if result.returncode:raise RuntimeError(name+': '+result.stdout[-4000:])
        return result.stdout
    groups_path=lib/'cmake/ProductionSourceGroups.cmake'
    groups={}
    for group,body in re.findall(r'set\(PRESONUS_(common|cs18|rm)_SOURCES\s*\n(.*?)\n\)',groups_path.read_text(),re.S):
        names=body.split()
        assert names and all(name.startswith('src/') and name.endswith('.cpp') for name in names)
        assert len(names)==len(set(names))
        groups[group]=set(names)
    assert set(groups)=={'common','cs18','rm'}
    all_sources=set().union(*groups.values())
    assert sum(map(len,groups.values()))==len(all_sources),'overlapping production partitions'
    assert all_sources=={str(path.relative_to(lib)) for path in (lib/'src').rglob('*.cpp')},'unclassified production CPP'
    integration=json.loads((lib/'validation/integration.json').read_text())
    assert integration['platform']=='linux' and integration['ctest_passed']
    for name,digest in integration['files'].items():assert sha(lib/name)==digest,name
    assert sha(repo/integration['test_log'])==integration['test_log_sha256']
    snapshot={name:sha(lib/name) for name in all_sources|{'CMakeLists.txt','cmake/CommonObjects.cmake','cmake/ProductionSourceGroups.cmake','candidates/common-build/consumer-dice-hierarchy/CMakeLists.txt','candidates/common-build/smoke_common.hpp','candidates/common-build/smoke_server.cpp','tests/installed_client_hierarchy_smoke.cpp','tests/dice_fixture_receivers.hpp'}}
    counts=check_production_compile_contracts(lib,build,groups)
    sdk=build/'upstream-core/sdk'
    sdk_hashes={str(path.relative_to(sdk)):sha(path) for path in sdk.rglob('*') if path.is_file()}
    assert all(name in sdk_hashes for name in (
        'lib/libcorelib.a', 'lib/libpresonus_core_allocator.a', 'lib/libpresonus_png.a',
        'lib/libpresonus_zlib.a'))
    for name,digest in sdk_hashes.items():assert sha(prefix/name)==digest,name
    pin=run('core-pin',['git','-C',repo/'third_party/ccl-framework','rev-parse','HEAD']).strip()
    assert pin=='e8cbdea4a4a20e15111f5a690798a259c0374b31'
    assert not run('core-clean',['git','-C',repo/'third_party/ccl-framework','status','--porcelain','--untracked-files=all']).strip()
    provider_headers={name:digest for name,digest in sdk_hashes.items() if name.startswith('include/')}
    upstream = repo/'third_party'
    png_source = upstream/'libpng-reference-1.6.10'
    zlib_source = upstream/'zlib-reference-1.2.11'
    codec_headers = {
        'png.h': png_source/'png.h',
        'pngconf.h': png_source/'pngconf.h',
        'pnglibconf.h': png_source/'scripts/pnglibconf.h.prebuilt',
        'zlib.h': zlib_source/'zlib.h',
        'zconf.h': build/'upstream-core/build/codec-includes/zconf.h',
    }
    codec_prefix = 'include/presonus-core-codecs/'
    assert {name.removeprefix(codec_prefix) for name in provider_headers
            if name.startswith(codec_prefix)} == set(codec_headers)
    for name, digest in provider_headers.items():
        if name.startswith(codec_prefix):
            origin = codec_headers[name.removeprefix(codec_prefix)]
        else:
            assert name.startswith('include/presonus-core-5/'), name
            origin = upstream/'ccl-framework'/name.removeprefix('include/presonus-core-5/')
        assert sha(origin) == digest, name
    # Separately pinned official curl headers are a provider closure, not Core
    # source or recovered application headers. Keep the installed union exact.
    curl_manifest=repo/'temp/tool-env/curl-dev/PROVIDER.json'
    assert sha(curl_manifest)=='b19c64d7605dbf2bbea3cebb422a7bf137b84b01a07ea28ee15d93bf95352703'
    curl=json.loads(curl_manifest.read_text())
    assert curl['header_version']=='8.5.0' and curl['runtime_version']=='8.5.0'
    assert sha(Path(curl['runtime']['path']))==curl['runtime']['sha256']
    curl_headers={}
    for row in curl['headers']:
        origin=repo/row['path']
        relative=origin.relative_to(Path(curl['include_directory']))
        assert relative.parts[0]=='curl' and len(relative.parts)==2
        assert sha(origin)==row['sha256']
        name='include/presonus-curl-8.5.0/'+relative.as_posix()
        assert name not in curl_headers
        curl_headers[name]=row['sha256']
    assert len(curl_headers)==12
    curl_license=repo/curl['license']['path']
    assert sha(curl_license)==curl['license']['sha256']
    curl_data=prefix/'share/presonus_uc/providers/curl-8.5.0'
    assert sha(curl_data/'copyright')==curl['license']['sha256']
    assert sha(curl_data/'PROVIDER.json')==sha(curl_manifest)
    app_headers={name:digest for name,digest in integration['files'].items() if name.startswith('include/presonus/')}
    installed={str(path.relative_to(prefix)):sha(path) for path in (prefix/'include').rglob('*') if path.is_file()}
    assert installed=={**app_headers,**provider_headers,**curl_headers}
    with registry_snapshot(lib,args.registry_db) as registry:
        ready=registry.ready['functions']
        registry_source=registry.provenance()
    required={'presonus_uc':{row['mangled'] for row in ready}}
    for role,target in (('client','presonus_cs18_components'),('server','presonus_rm_components')):
        identity=json.loads((lib/'recovered-all'/role/'manifest.json').read_text())['sha256']
        required[target]={row['mangled'] for row in ready if row['original_elf_sha256']==identity}
    archives={}
    exact_local_bindings={}
    for target,names in required.items():
        path=prefix/'lib'/('lib'+target+'.a')
        output=run('nm-'+target,['nm','-g','--defined-only',path])
        actual={line.split()[-1] for line in output.splitlines() if len(line.split())>=3 and line.split()[-2] in ('T','W','V','D','B','R','S')}
        missing=names-actual
        if missing:
            exact_local_bindings[target]=verify_upgrade_task_locals(repo,build,prefix,target,missing,groups,run,args.local_symbol_receipts)
            actual.update(missing)  # Only after every requested complete finite group passed its owning-object/installed-role verifier.
        assert names<=actual,(target,sorted(names-actual))
        assert sha(path)==sha(build/path.name)
        archives[target]=dict(sha256=sha(path),required_original_mangles=sorted(names))
    relocated=work/'relocated-prefix';shutil.copytree(prefix,relocated)
    for path in (relocated/'lib/cmake').rglob('*.cmake'):
        text=path.read_text();assert str(repo) not in text and '/upstream-core/sdk' not in text,path
    exports=(relocated/'lib/cmake/presonus_uc/presonus_uc_targets.cmake').read_text()
    private_math='src/DSP/SinglePole.cpp' in groups['rm']
    assert private_math
    installed_link_interfaces={}
    for target in ('presonus::uc','presonus::cs18_components','presonus::rm_components'):
        assert 'add_library('+target+' STATIC IMPORTED)' in exports
        blocks=re.findall(r'set_target_properties\('+re.escape(target)+r' PROPERTIES\n(.*?)\n\)',exports,re.S)
        assert len(blocks)==1,target
        interfaces=re.findall(r'^\s*INTERFACE_LINK_LIBRARIES "([^"]*)"\s*$',blocks[0],re.M)
        expected=['PresonusCore::Provider']
        if private_math:expected.append('presonus::private_glibc29')
        expected.append('PresonusCurlSourceProvider')
        assert len(interfaces)==1 and interfaces[0].split(';')==expected,(target,interfaces,expected)
        installed_link_interfaces[target]=expected
    private_math_archive_sha256=None
    if private_math:
        private_archive=prefix/'lib/libpresonus_private_glibc29.a'
        assert sha(private_archive)==sha(build/'private-glibc29-provider/libpresonus_private_glibc29.a')
        private_math_archive_sha256=sha(private_archive)
    dependencies=repo/'temp/core-upstream/external-dev/usr'
    cmake=lib/'.venv/bin/cmake'
    run('consumer-configure',[cmake,'-S',lib/'candidates/common-build/consumer-dice-hierarchy','-B',work/'consumer-build',
        '-DCMAKE_BUILD_TYPE=Release','-DCMAKE_EXE_LINKER_FLAGS=-Wl,--trace',
        '-Dpresonus_uc_DIR='+str(relocated/'lib/cmake/presonus_uc'),
        '-DCMAKE_PREFIX_PATH='+str(relocated)+';'+str(dependencies),
        '-DCoreDNSSD_LIBRARY='+str(dependencies/'lib/x86_64-linux-gnu/libdns_sd.so')])
    consumer_build = work/'consumer-build'
    link_trace = run('consumer-build',[cmake,'--build',consumer_build,'-j2'])
    for archive in ('libpresonus_png.a', 'libpresonus_zlib.a'):
        assert str(relocated/'lib'/archive) in link_trace.splitlines(), archive
    shared_codec = r'\blib(?:png[^\s/]*|z)\.so(?:[.\d]+)?\b'
    assert not re.search(shared_codec, link_trace), 'Unexpected shared codec in linker input'
    for role in ('client', 'server'):
        executable = consumer_build/f'installed_{role}_smoke'
        runtime = run('consumer-ldd-'+role, ['/usr/bin/ldd', executable])
        assert not re.search(shared_codec, runtime), executable
    run('consumer-tests',[lib/'.venv/bin/ctest','--test-dir',work/'consumer-build','--output-on-failure'])
    codec_audit = audit_relocated_codecs(lib, build, relocated, dependencies, work, run)
    assert snapshot=={name:sha(lib/name) for name in snapshot}
    report=dict(passed=True,production_cpp_compiled_once=True,production_units=len(all_sources),
        groups={key:len(value) for key,value in groups.items()},compile_counts=dict(counts),
        required_mangles={key:len(value) for key,value in required.items()},archives=archives,
        application_headers=len(app_headers),provider_headers=len(provider_headers),
        provider_commit=pin,source_hashes=snapshot,sdk_hashes=sdk_hashes,
        curl_source_provider=dict(manifest_sha256=sha(curl_manifest),headers=curl_headers,license=curl['license'],runtime=curl['runtime'],same_host_binding_only=True),
        integration_sha256=sha(lib/'validation/integration.json'),root_suites=integration['test_suites'],
        registry_source=registry_source,
        exact_local_bindings=exact_local_bindings,
        compile_commands_sha256=sha(build/'compile_commands.json'),
        relocated_role_consumers_passed=True,installed_link_interfaces=installed_link_interfaces,
        relocated_codec_consumers=codec_audit,
        private_math_archive_sha256=private_math_archive_sha256,commands=commands,tool_sha256=sha(Path(__file__)),
        application_startup_complete=False,original_arm_abi_verified=False,hardware_verified=False)
    (work/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    destination=lib/'validation/role-build-audit/runs'/stamp;destination.mkdir(parents=True)
    for path in work.iterdir():
        if path.is_file():shutil.copyfile(path,destination/path.name)
    evidence=repo/'evidence/recovery/2026-10-28/role-build-audit'/stamp
    shutil.copytree(destination,evidence)
    (evidence/'manifest.json').write_text(json.dumps({path.name:sha(path) for path in evidence.iterdir() if path.is_file()},indent=2)+'\n')
    print(json.dumps(dict(passed=True,proof=str((destination/'validation.json').relative_to(lib)),
        sha256=sha(destination/'validation.json'),units=len(all_sources),groups=report['groups'],mangles=report['required_mangles'])))


if __name__=='__main__':main()
