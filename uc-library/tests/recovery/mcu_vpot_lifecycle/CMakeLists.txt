# Exact original MCU lifecycle app instructions plus real pinned host providers.
# Native Core calls remain opaque; provider/ARM ABI equivalence is excluded.
add_executable(mcu_vpot_lifecycle_observers HostObservers.cpp)
add_executable(mcu_vpot_lifecycle_references HostReferences.cpp)
foreach(_mcu_lifecycle_target IN ITEMS mcu_vpot_lifecycle_observers mcu_vpot_lifecycle_references)
  target_compile_features(${_mcu_lifecycle_target} PRIVATE cxx_std_17)
  target_link_libraries(${_mcu_lifecycle_target} PRIVATE presonus::cs18_components)
  target_compile_options(${_mcu_lifecycle_target} PRIVATE -UNDEBUG -fno-lto -Ulinux -fno-rtti -Wno-multichar -ffunction-sections -fdata-sections)
  target_link_options(${_mcu_lifecycle_target} PRIVATE -Wl,--gc-sections)
endforeach()
target_link_options(mcu_vpot_lifecycle_observers PRIVATE -Wl,--wrap=_ZN4Core8Portable9Parameter14removeObserverEPNS0_14IParamObserverE)
add_test(NAME mcu_vpot_lifecycle_replay
  COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B
    "uc-library/tests/recovery/mcu_vpot_lifecycle/check.py"
    --executable "$<TARGET_FILE:mcu_vpot_lifecycle_observers>"
    --references-executable "$<TARGET_FILE:mcu_vpot_lifecycle_references>"
    --out "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/mcu-vpot-lifecycle")
set_tests_properties(mcu_vpot_lifecycle_replay PROPERTIES WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}")

