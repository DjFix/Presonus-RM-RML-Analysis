add_executable(PlanFinalHandlersReplay tests/recovery/plan_final_handlers/Replay.cpp)
target_compile_features(PlanFinalHandlersReplay PRIVATE cxx_std_20)
target_compile_options(PlanFinalHandlersReplay PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-inline -fno-devirtualize -MD)
target_link_libraries(PlanFinalHandlersReplay PRIVATE presonus::cs18_components PresonusCore::Provider)
add_test(NAME PlanFinalHandlersReplay COMMAND "$<TARGET_FILE:PlanFinalHandlersReplay>" "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_handlers/tags.txt")

add_executable(PlanFinalSurfaceD0Replay tests/recovery/plan_final_surface_d0/Replay.cpp)
target_compile_features(PlanFinalSurfaceD0Replay PRIVATE cxx_std_20)
target_compile_options(PlanFinalSurfaceD0Replay PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-inline -fno-devirtualize -MD)
target_link_libraries(PlanFinalSurfaceD0Replay PRIVATE presonus::cs18_components PresonusCore::Provider)
add_test(NAME PlanFinalSurfaceD0Replay COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final/extra_check.py" --group surface_d0 --exe "$<TARGET_FILE:PlanFinalSurfaceD0Replay>" --fixtures "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_surface_d0")

add_executable(PlanFinalDisplayLifecyclesPagesReplay tests/recovery/plan_final_display_lifecycles_pages/Replay.cpp)
target_compile_features(PlanFinalDisplayLifecyclesPagesReplay PRIVATE cxx_std_20)
target_compile_options(PlanFinalDisplayLifecyclesPagesReplay PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-inline -fno-devirtualize -MD)
target_link_libraries(PlanFinalDisplayLifecyclesPagesReplay PRIVATE presonus::cs18_components PresonusCore::Provider)
target_link_options(PlanFinalDisplayLifecyclesPagesReplay PRIVATE -Wl,--wrap=_ZdlPv -Wl,--wrap=_ZdlPvm -Wl,--wrap=_ZdaPv -Wl,--wrap=_Znam)
add_test(NAME PlanFinalDisplayLifecyclesPagesReplay COMMAND "$<TARGET_FILE:PlanFinalDisplayLifecyclesPagesReplay>")
set_tests_properties(PlanFinalDisplayLifecyclesPagesReplay PROPERTIES TIMEOUT 120)

add_executable(PlanFinalDisplayLifecyclesFocusReplay tests/recovery/plan_final_display_lifecycles_focus/Replay.cpp)
target_compile_features(PlanFinalDisplayLifecyclesFocusReplay PRIVATE cxx_std_20)
target_compile_options(PlanFinalDisplayLifecyclesFocusReplay PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-inline -fno-devirtualize -MD)
target_link_libraries(PlanFinalDisplayLifecyclesFocusReplay PRIVATE presonus::cs18_components PresonusCore::Provider)
target_link_options(PlanFinalDisplayLifecyclesFocusReplay PRIVATE -Wl,--wrap=_ZdlPv -Wl,--wrap=_ZdlPvm -Wl,--wrap=_ZN4Core8Portable7ControlD2Ev)
add_test(NAME PlanFinalDisplayLifecyclesFocusReplay COMMAND "$<TARGET_FILE:PlanFinalDisplayLifecyclesFocusReplay>")
set_tests_properties(PlanFinalDisplayLifecyclesFocusReplay PROPERTIES TIMEOUT 120)

add_executable(PlanFinalSharedInterfacesComponentD0Replay tests/recovery/plan_final_shared_interfaces_component_d0/Replay.cpp)
target_compile_features(PlanFinalSharedInterfacesComponentD0Replay PRIVATE cxx_std_20)
target_compile_options(PlanFinalSharedInterfacesComponentD0Replay PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-inline -fno-devirtualize -MD)
target_link_libraries(PlanFinalSharedInterfacesComponentD0Replay PRIVATE presonus::cs18_components PresonusCore::Provider)
add_test(NAME PlanFinalSharedInterfacesComponentD0Replay COMMAND "$<TARGET_FILE:PlanFinalSharedInterfacesComponentD0Replay>")
set_tests_properties(PlanFinalSharedInterfacesComponentD0Replay PROPERTIES TIMEOUT 120)

add_executable(PlanFinalSharedInterfacesTargetedD1Replay tests/recovery/plan_final_shared_interfaces_targeted_d1/Replay.cpp)
target_compile_features(PlanFinalSharedInterfacesTargetedD1Replay PRIVATE cxx_std_20)
target_compile_options(PlanFinalSharedInterfacesTargetedD1Replay PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-inline -fno-devirtualize -MD)
target_link_libraries(PlanFinalSharedInterfacesTargetedD1Replay PRIVATE presonus::rm_components PresonusCore::Provider)
add_test(NAME PlanFinalSharedInterfacesTargetedD1Replay COMMAND "$<TARGET_FILE:PlanFinalSharedInterfacesTargetedD1Replay>")
set_tests_properties(PlanFinalSharedInterfacesTargetedD1Replay PROPERTIES TIMEOUT 120)

add_executable(PlanFinalSharedInterfacesMackieD0Replay tests/recovery/plan_final_shared_interfaces_mackie_d0/Replay.cpp)
target_compile_features(PlanFinalSharedInterfacesMackieD0Replay PRIVATE cxx_std_20)
target_compile_options(PlanFinalSharedInterfacesMackieD0Replay PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-inline -fno-devirtualize -MD)
target_link_libraries(PlanFinalSharedInterfacesMackieD0Replay PRIVATE presonus::cs18_components PresonusCore::Provider)
add_test(NAME PlanFinalSharedInterfacesMackieD0Replay COMMAND "$<TARGET_FILE:PlanFinalSharedInterfacesMackieD0Replay>")
set_tests_properties(PlanFinalSharedInterfacesMackieD0Replay PROPERTIES TIMEOUT 120)

add_executable(PlanFinalSharedInterfacesLpfD1Replay tests/recovery/plan_final_shared_interfaces_lpf_d1/Replay.cpp)
target_compile_features(PlanFinalSharedInterfacesLpfD1Replay PRIVATE cxx_std_20)
target_compile_options(PlanFinalSharedInterfacesLpfD1Replay PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-inline -fno-devirtualize -MD)
target_link_libraries(PlanFinalSharedInterfacesLpfD1Replay PRIVATE presonus::cs18_components PresonusCore::Provider)
target_link_options(PlanFinalSharedInterfacesLpfD1Replay PRIVATE -Wl,--wrap=_ZN4Core8Portable9Parameter14removeObserverEPNS0_14IParamObserverE)
add_test(NAME PlanFinalSharedInterfacesLpfD1Replay COMMAND "$<TARGET_FILE:PlanFinalSharedInterfacesLpfD1Replay>")
set_tests_properties(PlanFinalSharedInterfacesLpfD1Replay PROPERTIES TIMEOUT 120)

add_executable(PlanFinalSharedInterfacesMessengerD0Replay tests/recovery/plan_final_shared_interfaces_messenger_d0/Replay.cpp)
target_compile_features(PlanFinalSharedInterfacesMessengerD0Replay PRIVATE cxx_std_20)
target_compile_options(PlanFinalSharedInterfacesMessengerD0Replay PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-inline -fno-devirtualize -MD)
target_link_libraries(PlanFinalSharedInterfacesMessengerD0Replay PRIVATE presonus::rm_components PresonusCore::Provider)
target_link_options(PlanFinalSharedInterfacesMessengerD0Replay PRIVATE -Wl,--wrap=pthread_mutex_destroy)
add_test(NAME PlanFinalSharedInterfacesMessengerD0Replay COMMAND "$<TARGET_FILE:PlanFinalSharedInterfacesMessengerD0Replay>")

add_executable(PlanFinalSharedInterfacesMackieComponentD0Replay tests/recovery/plan_final_shared_interfaces_mackie_component_d0/Replay.cpp)
target_compile_features(PlanFinalSharedInterfacesMackieComponentD0Replay PRIVATE cxx_std_20)
target_compile_options(PlanFinalSharedInterfacesMackieComponentD0Replay PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-inline -fno-devirtualize -MD)
target_link_libraries(PlanFinalSharedInterfacesMackieComponentD0Replay PRIVATE presonus::cs18_components PresonusCore::Provider)
add_test(NAME PlanFinalSharedInterfacesMackieComponentD0Replay COMMAND "$<TARGET_FILE:PlanFinalSharedInterfacesMackieComponentD0Replay>")

add_executable(PlanFinalIconManagerD1Replay tests/recovery/plan_final_display_lifecycles_icons/test.cpp)
target_compile_features(PlanFinalIconManagerD1Replay PRIVATE cxx_std_20)
target_compile_options(PlanFinalIconManagerD1Replay PRIVATE -UNDEBUG -fno-rtti -fno-lto -MD)
target_link_options(PlanFinalIconManagerD1Replay PRIVATE -Wl,--wrap=_ZdlPv -Wl,--wrap=_ZdlPvm -Wl,--wrap=_ZdaPv -Wl,--wrap=_Znam)
target_link_libraries(PlanFinalIconManagerD1Replay PRIVATE presonus::cs18_components PresonusCore::Provider)
add_test(NAME PlanFinalIconManagerD1Replay COMMAND "$<TARGET_FILE:PlanFinalIconManagerD1Replay>" "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_display_lifecycles_icons/icons")


add_executable(PlanFinalSharedInterfacesSceneLoaderD0Replay tests/recovery/plan_final_shared_interfaces_scene_loader_d0/Replay.cpp)
target_compile_features(PlanFinalSharedInterfacesSceneLoaderD0Replay PRIVATE cxx_std_20)
target_compile_options(PlanFinalSharedInterfacesSceneLoaderD0Replay PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-inline -MD)
target_link_libraries(PlanFinalSharedInterfacesSceneLoaderD0Replay PRIVATE presonus::rm_components PresonusCore::Provider)
add_test(NAME PlanFinalSharedInterfacesSceneLoaderD0Replay COMMAND "$<TARGET_FILE:PlanFinalSharedInterfacesSceneLoaderD0Replay>")

add_executable(PlanFinalLCDDisplayVariants_cs18 tests/recovery/plan_final_lcd_display_variants/Replay.cpp)
target_compile_features(PlanFinalLCDDisplayVariants_cs18 PRIVATE cxx_std_20)
target_compile_options(PlanFinalLCDDisplayVariants_cs18 PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-inline -MD)
target_link_options(PlanFinalLCDDisplayVariants_cs18 PRIVATE -Wl,--wrap=_ZdlPv -Wl,--wrap=_ZdlPvm)
target_link_libraries(PlanFinalLCDDisplayVariants_cs18 PRIVATE presonus::cs18_components PresonusCore::Provider)
add_test(NAME PlanFinalLCDDisplayVariants_cs18 COMMAND "$<TARGET_FILE:PlanFinalLCDDisplayVariants_cs18>")

add_executable(PlanFinalLCDDisplayVariants_rm tests/recovery/plan_final_lcd_display_variants/Replay.cpp)
target_compile_features(PlanFinalLCDDisplayVariants_rm PRIVATE cxx_std_20)
target_compile_options(PlanFinalLCDDisplayVariants_rm PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-inline -MD)
target_link_options(PlanFinalLCDDisplayVariants_rm PRIVATE -Wl,--wrap=_ZdlPv -Wl,--wrap=_ZdlPvm)
target_link_libraries(PlanFinalLCDDisplayVariants_rm PRIVATE presonus::rm_components PresonusCore::Provider)
add_test(NAME PlanFinalLCDDisplayVariants_rm COMMAND "$<TARGET_FILE:PlanFinalLCDDisplayVariants_rm>")

add_executable(PlanFinalMarkerPageComponentD0 tests/recovery/plan_final_surface_extra/PageD0Replay.cpp)
target_compile_features(PlanFinalMarkerPageComponentD0 PRIVATE cxx_std_20)
target_compile_options(PlanFinalMarkerPageComponentD0 PRIVATE -UNDEBUG -fno-rtti -fno-lto -MD)
target_link_libraries(PlanFinalMarkerPageComponentD0 PRIVATE presonus::cs18_components PresonusCore::Provider)
add_test(NAME PlanFinalMarkerPageComponentD0 COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_surface_extra/check.py" --group MarkerPageComponentD0 --exe "$<TARGET_FILE:PlanFinalMarkerPageComponentD0>" --fixture "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_surface_extra/MarkerPageComponentD0.json")

add_executable(PlanFinalStartPageComponentD0 tests/recovery/plan_final_surface_extra/PageD0Replay.cpp)
target_compile_features(PlanFinalStartPageComponentD0 PRIVATE cxx_std_20)
target_compile_options(PlanFinalStartPageComponentD0 PRIVATE -UNDEBUG -fno-rtti -fno-lto -MD)
target_link_libraries(PlanFinalStartPageComponentD0 PRIVATE presonus::cs18_components PresonusCore::Provider)
add_test(NAME PlanFinalStartPageComponentD0 COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_surface_extra/check.py" --group StartPageComponentD0 --exe "$<TARGET_FILE:PlanFinalStartPageComponentD0>" --fixture "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_surface_extra/StartPageComponentD0.json")

add_executable(PlanFinalCapturePageComponentD1 tests/recovery/plan_final_surface_extra/CaptureD1Replay.cpp)
target_compile_features(PlanFinalCapturePageComponentD1 PRIVATE cxx_std_20)
target_compile_options(PlanFinalCapturePageComponentD1 PRIVATE -UNDEBUG -fno-rtti -fno-lto -MD)
target_link_libraries(PlanFinalCapturePageComponentD1 PRIVATE presonus::cs18_components PresonusCore::Provider)
add_test(NAME PlanFinalCapturePageComponentD1 COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_surface_extra/check.py" --group CapturePageComponentD1 --exe "$<TARGET_FILE:PlanFinalCapturePageComponentD1>" --fixture "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_surface_extra/CapturePageComponentD1.json")

add_executable(PlanFinalEQGetter tests/recovery/plan_final_surface_extra/EQReplay.cpp)
target_compile_features(PlanFinalEQGetter PRIVATE cxx_std_20)
target_compile_options(PlanFinalEQGetter PRIVATE -UNDEBUG -fno-rtti -fno-lto -MD)
target_link_libraries(PlanFinalEQGetter PRIVATE presonus::cs18_components PresonusCore::Provider)
add_test(NAME PlanFinalEQGetter COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_surface_extra/check.py" --group EQGetter --exe "$<TARGET_FILE:PlanFinalEQGetter>" --fixture "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_surface_extra/EQGetter.json")

add_executable(PlanFinalSLMixerMappingReplay tests/recovery/reconstruction-200-02/large02_w01/driver.cpp)
target_link_libraries(PlanFinalSLMixerMappingReplay PRIVATE presonus_cs18_components)
target_sources(PlanFinalSLMixerMappingReplay PRIVATE $<TARGET_OBJECTS:panel_hal_core_rtti>)
target_compile_options(PlanFinalSLMixerMappingReplay PRIVATE -O3 -UNDEBUG -frtti -fno-lto -fno-fast-math -ffp-contract=off)
target_link_options(PlanFinalSLMixerMappingReplay PRIVATE
  -Wl,--wrap=_ZN8Presonus10DelayTimer5resetEv
  -Wl,--wrap=_ZNK4Core8Portable9ParamList5byTagEi
  -Wl,--wrap=_ZN8Presonus12MappingTable15setControlColorEPKcS2_)
add_test(NAME PlanFinalSLMixerMappingReplay COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/reconstruction-200-02/large02_w01/replay.py" --executable "$<TARGET_FILE:PlanFinalSLMixerMappingReplay>" --fixtures "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_surface_existing08/SLMixerMapping-assertions01/fixtures.json")

# Root integration proposal; source CPP belongs once to the CS18 OBJECT partition.
add_executable(PlanFinalSurfaceRootControlsReplay tests/recovery/reconstruction-200-02/large02_w10/driver.cpp)
target_link_libraries(PlanFinalSurfaceRootControlsReplay PRIVATE presonus_cs18_components)
# CCL is built without C++ RTTI; this test subclasses its real NumericParam.
target_compile_options(PlanFinalSurfaceRootControlsReplay PRIVATE -O3 -UNDEBUG -fno-rtti)
target_link_options(PlanFinalSurfaceRootControlsReplay PRIVATE
  -Wl,--wrap=_ZN8Presonus7Surface14PanelRegistrar22invokeFaderCalibrationEb
  -Wl,--wrap=_ZN8Presonus5Panel9OutputPinC1Ei
  -Wl,--wrap=_ZN8Presonus5Panel9OutputPin3setEi
  -Wl,--wrap=_ZN8Presonus5Panel9OutputPinD1Ev
  -Wl,--wrap=_ZN8Presonus7Surface14PanelRegistrar14bumpFaderSpeedEi
  -Wl,--wrap=_ZN8Presonus7Surface14PanelRegistrar25bumpFaderTouchSensitivityEi
  -Wl,--wrap=fopen -Wl,--wrap=fprintf -Wl,--wrap=__fprintf_chk
  -Wl,--wrap=fclose -Wl,--wrap=fwrite -Wl,--wrap=setvbuf -Wl,--wrap=fputc)
add_test(NAME PlanFinalSurfaceRootControlsReplay COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/reconstruction-200-02/large02_w10/replay.py" --driver "$<TARGET_FILE:PlanFinalSurfaceRootControlsReplay>" --fixtures "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_surface_existing08/SurfaceRootControls-assertions01/fixtures.json")

add_executable(PlanFinalGroupsFiniteReplay tests/recovery/plan_final_groups_finite/Replay.cpp)
target_compile_features(PlanFinalGroupsFiniteReplay PRIVATE cxx_std_20)
target_compile_options(PlanFinalGroupsFiniteReplay PRIVATE -UNDEBUG -fno-rtti -fno-lto -MD)
target_link_libraries(PlanFinalGroupsFiniteReplay PRIVATE presonus::cs18_components PresonusCore::Provider)
add_test(NAME PlanFinalGroupsFiniteReplay COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_groups_finite/replay.py" "$<TARGET_FILE:PlanFinalGroupsFiniteReplay>" "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_groups_finite/fixtures.json" "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/plan-final-groups-finite/MISMATCH.json")

set_tests_properties(PlanFinalDisplayLifecyclesPagesReplay PlanFinalDisplayLifecyclesFocusReplay PlanFinalIconManagerD1Replay PlanFinalSharedInterfacesComponentD0Replay PlanFinalSharedInterfacesTargetedD1Replay PlanFinalSharedInterfacesMackieD0Replay PlanFinalSharedInterfacesLpfD1Replay PlanFinalSharedInterfacesMessengerD0Replay PlanFinalSharedInterfacesMackieComponentD0Replay PlanFinalHandlersReplay PlanFinalSurfaceD0Replay PlanFinalSharedInterfacesSceneLoaderD0Replay PlanFinalLCDDisplayVariants_cs18 PlanFinalLCDDisplayVariants_rm PlanFinalMarkerPageComponentD0 PlanFinalStartPageComponentD0 PlanFinalCapturePageComponentD1 PlanFinalEQGetter PlanFinalSLMixerMappingReplay PlanFinalSurfaceRootControlsReplay PlanFinalGroupsFiniteReplay PROPERTIES TIMEOUT 120 WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}")

add_executable(PlanFinalAliasContractReplay tests/recovery/plan_final_alias_contract/Replay.cpp)
target_compile_features(PlanFinalAliasContractReplay PRIVATE cxx_std_20)
target_compile_options(PlanFinalAliasContractReplay PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-inline -MD)
target_link_libraries(PlanFinalAliasContractReplay PRIVATE presonus::rm_components PresonusCore::Provider)
add_test(NAME PlanFinalAliasContractReplay COMMAND "$<TARGET_FILE:PlanFinalAliasContractReplay>")
set_tests_properties(PlanFinalAliasContractReplay PROPERTIES TIMEOUT 120 WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}")

add_executable(PlanFinalSubAssignFiniteReplay tests/recovery/plan_final_subassign_finite/Replay.cpp)
target_compile_features(PlanFinalSubAssignFiniteReplay PRIVATE cxx_std_20)
target_compile_options(PlanFinalSubAssignFiniteReplay PRIVATE -UNDEBUG -fno-rtti -fno-lto -MD)
target_link_libraries(PlanFinalSubAssignFiniteReplay PRIVATE presonus::cs18_components PresonusCore::Provider)
add_test(NAME PlanFinalSubAssignFiniteReplay COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_subassign_finite/replay.py" "$<TARGET_FILE:PlanFinalSubAssignFiniteReplay>" "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_subassign_finite/fixtures.json" "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/plan-final-subassign-finite/MISMATCH.json")
set_tests_properties(PlanFinalSubAssignFiniteReplay PROPERTIES TIMEOUT 120 WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}")
