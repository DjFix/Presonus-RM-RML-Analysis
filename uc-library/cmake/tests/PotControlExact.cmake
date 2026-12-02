# Include after the recovery11 helpers in ProductionRecoveryReplays.cmake.
if(BUILD_TESTING)
  recovery11_executable(PotControlExactReplay tests/recovery/pot_control_exact/Replay.cpp cs18)
  target_compile_options(PotControlExactReplay PRIVATE -UNDEBUG -fno-fast-math -ffunction-sections -fdata-sections)
  target_link_options(PotControlExactReplay PRIVATE "LINKER:--gc-sections" "LINKER:--wrap=_ZdlPv" "LINKER:--wrap=_ZdlPvm" "LINKER:--wrap=_ZN4Core8Portable7ControlD2Ev")
  recovery11_test(PotControlExactReplay "${_recovery11_python}"
    "${PRESONUS_REPOSITORY_ROOT}/uc-library/tests/recovery/pot_control_exact/check.py"
    --exe "$<TARGET_FILE:PotControlExactReplay>"
    --fixture "${PRESONUS_REPOSITORY_ROOT}/uc-library/tests/recovery/pot_control_exact/fixtures.json")
  recovery11_test(PotControlExactNative "${_recovery11_python}"
    "${PRESONUS_REPOSITORY_ROOT}/uc-library/tests/recovery/pot_control_exact/native.py"
    --root "${PRESONUS_REPOSITORY_ROOT}"
    --verify "${PRESONUS_REPOSITORY_ROOT}/uc-library/tests/recovery/pot_control_exact/fixtures.json")
endif()
