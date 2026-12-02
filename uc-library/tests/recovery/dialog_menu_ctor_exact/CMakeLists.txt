# Exact constructor entry/default-state test. Production body stays unchanged.
add_executable(dialog_menu_ctor_exact_replay "${CMAKE_CURRENT_LIST_DIR}/Replay.cpp")
target_link_libraries(dialog_menu_ctor_exact_replay PRIVATE presonus_uc PresonusCore::Provider)
target_compile_options(dialog_menu_ctor_exact_replay PRIVATE -fno-rtti -UNDEBUG)
add_test(NAME dialog_menu_ctor_exact_replay COMMAND
  "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" "-B"
  "${CMAKE_CURRENT_LIST_DIR}/check.py"
  "--exe" "$<TARGET_FILE:dialog_menu_ctor_exact_replay>"
  "--object" "${CMAKE_BINARY_DIR}/CMakeFiles/presonus_common_objects.dir/src/Presonus/IDAWDialogHandler.cpp.o"
  "--fixtures" "${PRESONUS_REPOSITORY_ROOT}/uc-library/tests/recovery/rolling_dialog_debug/fixtures.json"
  "--mixer" "${PRESONUS_REPOSITORY_ROOT}/rootfs/RML16AI_Rack_13731/home/root/mixer"
  "--surface" "${PRESONUS_REPOSITORY_ROOT}/rootfs/CS18_v13840/home/root/surface"
  "--out" "${CMAKE_CURRENT_BINARY_DIR}/dialog_menu_ctor_exact-proof.json")
set_tests_properties(dialog_menu_ctor_exact_replay PROPERTIES WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}")
