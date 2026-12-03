# One existing regression CPP: default mode tests actual Surface insertion;
# CLI mode compares canonical base/GPIO owning lifecycle against exact native fixtures.
add_executable(PlanFinalControlGroupProductionOwnershipReplay tests/recovery/plan_final_control_group_ownership/Replay.cpp)
target_compile_features(PlanFinalControlGroupProductionOwnershipReplay PRIVATE cxx_std_20)
target_compile_options(PlanFinalControlGroupProductionOwnershipReplay PRIVATE -UNDEBUG -fno-rtti -fno-inline -fno-lto -MD)
target_link_libraries(PlanFinalControlGroupProductionOwnershipReplay PRIVATE presonus::cs18_components PresonusCore::Provider)
set(_ownership_link_map "${CMAKE_CURRENT_BINARY_DIR}/PlanFinalControlGroupProductionOwnershipReplay.map")
target_link_options(PlanFinalControlGroupProductionOwnershipReplay PRIVATE
  -Wl,--wrap=_ZN8Presonus5Panel7ControlD2Ev -Wl,--wrap=_ZdlPv -Wl,--wrap=_ZdlPvm
  "-Wl,-Map=${_ownership_link_map}")
add_test(NAME PlanFinalControlGroupProductionOwnershipReplay COMMAND
  "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/tools/recovery/replay_control_group_ownership.py"
  --executable "$<TARGET_FILE:PlanFinalControlGroupProductionOwnershipReplay>"
  --base-object "${CMAKE_BINARY_DIR}/CMakeFiles/presonus_common_objects.dir/src/surface_panel/ControlGroup.cpp.o"
  --gpio-object "${CMAKE_BINARY_DIR}/CMakeFiles/presonus_common_objects.dir/src/Presonus/Panel/GPIOControlGroup.cpp.o"
  --archive "$<TARGET_FILE:presonus_cs18_components>"
  --link-map "${_ownership_link_map}"
  --base-fixtures "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_control_group_ownership/control-group-native.json"
  --base-sha256 "daf0747df840db5fd1a1b8291b90a24cf9f28ec4a5e9bf9d5f57bfd65d327f85"
  --gpio-fixtures "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_control_group_ownership/gpio-group-native.json"
  --gpio-sha256 "08ba8ec3b382e07dec0f6599b6990988f8bc0396ef7d9cbf697187a2b46a31fa"
  --out "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/plan-final-control-group-owning/proof.json")
set_tests_properties(PlanFinalControlGroupProductionOwnershipReplay PROPERTIES
  WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 120)
