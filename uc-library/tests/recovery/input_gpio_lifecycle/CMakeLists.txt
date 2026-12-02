# Test-only existing implementation audit; the runner never builds or compiles.
add_executable(input_gpio_lifecycle_tests Replay.cpp $<TARGET_OBJECTS:panel_hal_core_rtti>)
target_compile_features(input_gpio_lifecycle_tests PRIVATE cxx_std_17)
target_compile_options(input_gpio_lifecycle_tests PRIVATE -frtti -fno-lto -UNDEBUG)
target_link_options(input_gpio_lifecycle_tests PRIVATE -fno-lto
  -Wl,--wrap=_ZN8Presonus5Panel7ControlC2Ei
  -Wl,--wrap=_ZN8Presonus5Panel8InputPinC1EiPNS0_16PinStateObserverE
  -Wl,--wrap=_ZN8Presonus5Panel8InputPin5setupEiPNS0_16PinStateObserverE
  -Wl,--wrap=_ZN8Presonus5Panel8InputPin13read_debounceEv
  -Wl,--wrap=_ZN8Presonus5Panel8InputPinD1Ev
  -Wl,--wrap=_ZN8Presonus5Panel7ControlD2Ev
  -Wl,--wrap=_ZN4Core8Portable9Parameter14removeObserverEPNS0_14IParamObserverE
  -Wl,--wrap=_ZdlPv
  -Wl,--wrap=_ZdlPvm
)
target_link_libraries(input_gpio_lifecycle_tests PRIVATE presonus::uc)
file(SHA256 "${CMAKE_CURRENT_SOURCE_DIR}/targets.json" _gpio_lifecycle_bindings_sha)
if(NOT _gpio_lifecycle_bindings_sha STREQUAL "0737e5a00dbeea0fcfdf6c25808a0740e8c75f4f37c4487330b14ae64a46fa26")
  message(FATAL_ERROR "GPIO native lifecycle bindings changed; explicit oracle review required")
endif()
set(_gpio_lifecycle_python "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python")
set(_gpio_lifecycle_out "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/input-gpio-lifecycle/evidence")
file(MAKE_DIRECTORY "${_gpio_lifecycle_out}")
add_test(NAME input_gpio_lifecycle_native_host_replay
  COMMAND "${_gpio_lifecycle_python}" -B "${CMAKE_CURRENT_SOURCE_DIR}/run.py"
    --executable "$<TARGET_FILE:input_gpio_lifecycle_tests>"
    --out "${_gpio_lifecycle_out}")
set_tests_properties(input_gpio_lifecycle_native_host_replay PROPERTIES
  WORKING_DIRECTORY "${_gpio_lifecycle_out}")
