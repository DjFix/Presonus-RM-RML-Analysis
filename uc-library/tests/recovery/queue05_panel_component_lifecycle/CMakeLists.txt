add_library(queue05_panel_lifecycle_entry OBJECT
  "${PROJECT_SOURCE_DIR}/src/Presonus/Panel/PanelComponentLifecycle.cpp")
target_link_libraries(queue05_panel_lifecycle_entry PRIVATE presonus_rm_components)
target_compile_options(queue05_panel_lifecycle_entry PRIVATE
  -fno-rtti -fno-lto -finstrument-functions -UNDEBUG)
add_executable(queue05_panel_component_lifecycle Replay.cpp
  $<TARGET_OBJECTS:queue05_panel_lifecycle_entry>)
target_link_libraries(queue05_panel_component_lifecycle PRIVATE presonus_rm_components)
target_compile_options(queue05_panel_component_lifecycle PRIVATE -fno-rtti -fno-lto -UNDEBUG)
target_link_options(queue05_panel_component_lifecycle PRIVATE
  -Wl,--wrap=_ZN8Presonus10DelayTimerD1Ev
  -Wl,--wrap=_ZN4Core8Portable9ComponentD2Ev)
add_test(NAME queue05_panel_component_lifecycle
  COMMAND "${PROJECT_SOURCE_DIR}/.venv/bin/python" -B
    "${CMAKE_CURRENT_SOURCE_DIR}/replay.py"
    --executable "$<TARGET_FILE:queue05_panel_component_lifecycle>"
    --fixtures "${CMAKE_CURRENT_SOURCE_DIR}/fixtures.json"
    --fixture-sha256 dc6e2e37f88a661021b9389aea32aa4647af696beaae5ee0151d48d93a10fff3)
set_tests_properties(queue05_panel_component_lifecycle PROPERTIES
  WORKING_DIRECTORY "${PROJECT_SOURCE_DIR}/..")
