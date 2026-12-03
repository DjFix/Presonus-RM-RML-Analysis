# Proposal only. Include after original owners' production/header integration.
# No production source body is added here, and no owning OBJECT partition changes.
# getAvb requires genuine RTTI from these existing production TUs. Apply to the
# same owning TUs once; never compile separate test copies of provider bodies.
set_property(SOURCE
  "${CMAKE_CURRENT_SOURCE_DIR}/src/Presonus/Mixer/MixerComponentBase.cpp"
  "${CMAKE_CURRENT_SOURCE_DIR}/src/Presonus/AVB/AvbComponentRouting.cpp"
  "${CMAKE_CURRENT_SOURCE_DIR}/src/Presonus/UC/ServerComponent.cpp"
  APPEND PROPERTY COMPILE_OPTIONS -frtti)

set(_pf09_test_root "${PRESONUS_REPOSITORY_ROOT}/uc-library/tests/recovery")
function(pf09_supplemental_test target folder fixture)
  set(test_dir "${_pf09_test_root}/${folder}")
  add_executable(${target} "${test_dir}/Replay.cpp")
  target_link_libraries(${target} PRIVATE presonus::rm_components)
  target_compile_features(${target} PRIVATE cxx_std_17)
  target_compile_options(${target} PRIVATE
    -UNDEBUG -fno-lto -Ulinux -Wno-multichar -MD
    -ffunction-sections -fdata-sections)
  target_link_options(${target} PRIVATE -fno-lto -Wl,--gc-sections)
  add_test(NAME ${folder}
    COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B
      "${test_dir}/check.py"
      --executable "$<TARGET_FILE:${target}>"
      --fixture "${test_dir}/${fixture}"
      --bindings "${test_dir}/bindings.json"
      --out "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/${folder}")
  set_tests_properties(${folder} PROPERTIES
    WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 600)
endfunction()

pf09_supplemental_test(PlanFinalMixerGetAvbReplay plan_final_mixer_get_avb native-fixtures.json)
target_compile_options(PlanFinalMixerGetAvbReplay PRIVATE -frtti)

pf09_supplemental_test(PlanFinalPanelInputReplay plan_final_panel_input native-fixtures.txt)
target_compile_options(PlanFinalPanelInputReplay PRIVATE -fno-rtti)
target_link_options(PlanFinalPanelInputReplay PRIVATE
  -Wl,--wrap=_ZNK8Presonus5Panel12ControlGroup5byTagEi)

pf09_supplemental_test(PlanFinalRegistrarStartReplay plan_final_registrar_start native-fixtures.json)
target_compile_options(PlanFinalRegistrarStartReplay PRIVATE -fno-rtti)
foreach(boundary printf __printf_chk usleep fopen open socket ioctl read write close)
  target_link_options(PlanFinalRegistrarStartReplay PRIVATE "-Wl,--wrap=${boundary}")
endforeach()

pf09_supplemental_test(PlanFinalFxPresetReplay plan_final_fx_preset native-fixtures.json)
target_compile_options(PlanFinalFxPresetReplay PRIVATE -fno-rtti)
# Exact accepted test-TU optimization/language profiles, distinct from production.
# getAvb current03: O3/default C++17; panel/start: O2/C++17; FX: O2/C++20.
target_compile_options(PlanFinalMixerGetAvbReplay PRIVATE -O3)
target_compile_options(PlanFinalPanelInputReplay PRIVATE -O2)
target_compile_options(PlanFinalRegistrarStartReplay PRIVATE -O2)
target_compile_options(PlanFinalFxPresetReplay PRIVATE -O2)
target_compile_features(PlanFinalFxPresetReplay PRIVATE cxx_std_20)
